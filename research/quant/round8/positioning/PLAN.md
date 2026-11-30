# Crowded positioning as a timing signal for BTC, ETH and SOL: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** When traders pile into leveraged bets (high perpetual funding, open interest surging with price, a rich
perp-vs-spot basis, or a rush of US spot-ETF money), does BTC's, ETH's or SOL's next day or next week go worse? And
is the link strong enough that a simple rule beats just holding, after costs, on years the rule was not tuned on?
Two rules per signal and coin: **LO** (long only: hold the coin on spot, step aside into cash while "crowded") and
**LS** (perpetual futures: long normally, short while "crowded", paying or receiving the real funding).

Written at ~17:20 UTC (committed 17:27), before any data file was downloaded. Probing showed only metadata: which folders and file
dates exist on data.binance.vision (listed below), that Farside's flow pages answer without a login (page sizes
only), and that the live Binance futures API refuses this machine (HTTP 451). No price, funding, open interest,
basis or flow value has been read. Changes after this commit go in the Amendments table at the end, with the time
and whether they were decided before any of their data was read.

Known beforehand, not from this data (honesty): round 6 (research/quant/round6/altmom and trend, "The answer"
sections) reported holding BTC Dec 2023 - Nov 2026 at about +14% a year (worst drop -52%), SOL at about +4% a year,
and that a 4-week-momentum or 50-day-average filter on BTC did better than holding but within luck. General
knowledge up to mid-2026: the big crypto falls (2021 May, 2022 Luna/FTX, Aug 2024, the Oct 10, 2025 liquidation
crash). Nothing about memecoins or the owner's bot is touched.

## 1. What the literature says (read Nov 30, 2026)

| Source | What it found | Bearing on this test |
|---|---|---|
| Schmeling, Schrimpf and Todorov, "Crypto carry", BIS Working Paper 1087 (Apr 2023, rev. Oct 2025; Management Science) https://www.bis.org/publ/work1087.htm | The futures-spot gap ("carry") averages over 10% a year and can hit 40-60%; it reflects leveraged demand from smaller trend-chasing investors and scarce arbitrage capital; **a high carry predicts future price crashes** and comes with dearer crash insurance. (Abstract-level: the full PDF was not reachable from here.) | The basis (family 4) and funding (family 1) hypotheses: rich carry = crowded longs = step aside. |
| He, Manela, Ross and von Wachter, "Fundamentals of Perpetual Futures", arXiv 2212.06888 (v7, Sep 2026) https://arxiv.org/abs/2212.06888 | Perp-spot deviations are large, co-move across coins and **shrank over time** (and after Binance's 2022 portfolio margining); **past returns predict higher deviations** (extrapolative demand for leverage); same-day correlation of funding with spot returns is small and positive (0.08-0.23). | Funding and basis may mostly *follow* price; their edge may have faded. |
| Christin, Routledge, Soska and Zetlin-Jones, "The Crypto Carry Trade" (CMU, Aug 2022) https://www.andrew.cmu.edu/user/azj/files/CarryTrade.v1.0.pdf | Short perp + long spot earned in-sample Sharpe 7-10: the volume is driven by the long side. | Longs pay heavily to be long; a perp-long rule carries that cost. |
| Borri, Liu, Tsyvinski and Wu, "Cryptocurrency as an Investable Asset Class: Coming of Age", arXiv 2510.14435 (Feb 2026) https://arxiv.org/abs/2510.14435 | The carry trade's Sharpe fell from 6.45 (2020-2025) to 4.06 from 2024 and **turned negative in 2025**: funding premia compressed. | Crowding premia are fading in exactly our scored years. |
| FalconX, "What can spot ETF flows tell us about the trajectory of Bitcoin prices?" (Oct 2024) https://falconx.io/newsroom/what-can-spot-etf-flows-tell-us-about-the-trajectory-of-bitcoin-prices-a-preliminary-statistical-investigation | 10 months of data: weak positive link (7-day correlation 0.30; Granger p = 0.004; impulse peaks ~+1.2% after 3-4 days). Not peer reviewed. | Flows might lead price (momentum), the opposite of "crowded". |
| DWF Labs on ETF flows (2026; reported by Cointelegraph https://cointelegraph.com/news/bitcoin-etf-flows-follow-price-trends-dwf-labs) | Flows **follow** price: correlation 0.54 with the previous 5 sessions, 0.03 with the next 5. | Flows may carry no news about tomorrow. |
| Practitioner notes: K33 Research on leverage build-ups (The Block, Nov 2025 https://www.theblock.co/post/379464/bitcoin-derivatives-market-forming-dangerous-setup-as-hopes-of-swift-bounce-fuel-rapid-leverage-climb-k33), CryptoQuant on funding extremes (https://cryptoquant.com/insights/quicktake/67a56023f554423ca5c82592-Monitoring-Binance-Funding-Rates-Will-Bitcoin-Rebound-After-Extreme-Fear) | Leverage build-ups and funding extremes are watched as warning signs; event studies are small (e.g. 7 long squeezes) and mixed. | Motivation only; no systematic evidence. |

## 2. Data (public, keyless; about one request a second; User-Agent "research-script")

| What | Source | Span (from the listings) |
|---|---|---|
| Spot daily candles BTCUSDT, ETHUSDT, SOLUSDT | data.binance.vision `spot/monthly/klines/<S>/1d/`, Nov 2026 from `spot/daily/` | BTC, ETH 2017-08; SOL 2020-08; to 2026-11-29 |
| USD-M perpetual daily candles (same symbols) | `futures/um/monthly/klines/<S>/1d/` + daily for Nov 2026 | BTC, ETH 2020-01; SOL 2020-09 (the archive starts there) |
| Funding settlements | `futures/um/monthly/fundingRate/<S>/` | BTC, ETH 2020-01; SOL 2020-09; **to 2026-10** (see the November rule below) |
| Open interest (5-minute snapshots, in coins and in dollars) | `futures/um/daily/metrics/<S>/` | BTC 2020-09-01; ETH, SOL 2021-12-01; to 2026-11-29 |
| Premium index, 1-minute (only to rebuild November 2026 funding, and to check that rebuild on Sep-Oct 2026) | `futures/um/monthly/premiumIndexKlines/<S>/1m/` (Sep, Oct 2026) and `daily/` (Nov 1-29, 2026) | - |
| US spot-ETF daily net flows (US$m, the "Total" column) | Farside Investors, `farside.co.uk/bitcoin-etf-flow-all-data/` and `/ethereum-etf-flow-all-data/` (public, no login; robots.txt allows all; no terms page restricting reuse was found, only a privacy notice; two page loads, attributed) | BTC from 2024-01-11; ETH from 2024-07-23 |

**Liquidations (family 3): dropped.** The only keyless archive found is Binance's `futures/cm/daily/liquidationSnapshot`:
coin-margined contracts only (a small side market), 2023-06-25 to 2024-10-14 (about 16 months), and Binance's
liquidation stream is a snapshot that shows at most one order per symbol per second. That leaves 5 months to tune and
11 to score, from a partial count. Bybit's public archive (public.bybit.com) has no liquidations; Binance's live API
refuses this machine. Not faked: no proxy for liquidations is substituted.

**November 2026 funding.** The monthly funding file for November is not published yet and the live API is refused.
Rule fixed now: rebuild each 8-hour settlement from the 1-minute premium index with Binance's published formula
(funding = time-weighted average premium P + clamp(0.01% - P, -0.05%, +0.05%), weights 1..n rising through the
interval; for any symbol with another interval in its file, that interval). Check the rebuild against the real
settlements of Sep 1 - Oct 31, 2026, before any return: if the correlation of daily sums is >= 0.95 and the median
absolute error per settlement <= 0.0005 percentage points, use the rebuild for Nov 1-29; otherwise **every** scored
period ends on Oct 31, 2026. Either way the outcome goes in `checks.json`.

**Checks, before any return (`checks.json`):** missing days per series; spot vs perp close gaps over 2% (count);
funding settlements per day (expected 3 for an 8-hour interval) and the interval hours; metrics rows per day (288
expected) and zero or missing open interest; Farside rows parsed, empty cells, and days where the issuers' columns
do not add up to the Total (beyond 1.0 US$m rounding). Data rule: a series with more than 1% of its days missing in
a period it is used for is reported, and if it is more than 5%, that signal-coin pair is dropped (amendment logged).

Raw files go to the scratch folder (one folder per source), never into the repository; deleted at the end.

## 3. Timing: what is known when

- A **day** is a UTC calendar day. The decision is made at the close of day t (00:00 UTC of t+1) with only what is
  known by then: the spot and perp closes of t; the funding settlements at 08:00 and 16:00 of t and at 00:00 of
  t+1 (each assigned to the day that ends at or just after it); open interest from the last 5-minute row of day t;
  ETF flows of US trading days up to **t-1** (Farside fills late in the US evening, so one day of lag).
- The trade is done at the close of day t (the price the signal reads; the slippage cost covers acting a few minutes
  late), so the new position earns day t+1's return. **Sensitivity (shown, not tested):** trading a full day late,
  at the close of t+1.
- Percentiles: "crowded" means the signal x_t is **above the 90th percentile of its own values over the previous
  365 days** (days t-365 to t-1; at least 180 values; ETF: trading-day values, at least 120). Fixed, not tuned.

## 4. The signals and the tuning grid (one frozen pick per family)

| Family | Signal x_t (per coin) | Grid (tuned) | Default |
|---|---|---|---|
| **FUND** perpetual funding | level: sum of the last 24 hours' settlements; or change: that sum minus its average over days t-7..t-1 | {level, change} x step-aside H in {1, 7} days | level, H = 7 |
| **OI** leverage build-up | % change of open interest **in coins** over N days; crowded only if the spot price also rose over the same N days | N in {1, 7} x H in {1, 7} | N = 7, H = 7 |
| **BASIS** perp vs spot | perp close / spot close - 1 at the daily close; or its 7-day average | {close, 7-day average} x H in {1, 7} | 7-day average, H = 7 |
| **ETF** US spot-ETF flows (BTC, ETH only) | sum of the latest 5 available trading days' total net flows (US$m) | none: no years before the ETFs existed to tune on | H = 7 |

Step-aside H: once crowded at the close of t, the rule is out (LO) or short (LS) for days t+1..t+H, renewed while
crowded. 12 tuned variants per coin (36) plus 2 ETF variants are computed; only the 11 frozen signal-coin pairs are
scored. The direction is fixed by the hypothesis (crowded = step aside / go short) and is not tuned.

**Selection (tuning years only):** for each family, the variant with the highest average, over the three coins, of
(LO rule's net Sharpe - holding's Sharpe); if the default is within 0.05 of the best, the default is kept. The pick
is written to `frozen.json` and committed before any scored day is computed. If no variant beats holding in tuning,
the best is still frozen and scored.

## 5. Time split

- **Tuning:** each pair's first signal day (data start + 180 days of look-back) to **2023-11-30**. Shorter histories,
  said plainly: FUND and BASIS: BTC, ETH from ~Jul 2020, SOL from ~Mar 2021 (3.4 and 2.7 years); OI: BTC from
  ~Mar 2021 (2.7 years), ETH and SOL from ~Jun 2022 (**1.5 years**); ETF: **none**.
- **Scored, once:** **2023-12-01 to 2026-11-29** (1,095 days; ends 2026-10-31 if the November funding rebuild fails
  its check). ETF pairs start at their first signal day (BTC ~Jul 2024, ETH ~Jan 2025), and holding is measured over
  the same span. Look-backs may reach into the tuning years; returns count only inside the scored period. Each rule
  starts the period in the state its signal says, with no entry cost; holding has no costs.

## 6. Rules, costs and cash (fixed now)

- **LO:** in = hold the coin on spot (Binance USDT pairs, USDT taken as $1); out = USDT. Cost **0.15% a side**
  (0.10% fee + 0.05% slippage) on each buy or sell.
- **LS:** position +1 (long perp) or -1 (short perp) at 1x the account, reset to 1x daily (that daily reset is not
  charged). Daily return = position x (perp close_t / perp close_t-1 - 1) - position x (day t's funding sum): a long
  pays positive funding, a short receives it (real settlements; the November rebuild if used). Cost **0.10% a side**
  (0.05% fee + 0.05% slippage); a flip long-to-short trades twice the account: 0.20%.
- **Cash earns 0** (USDT on the exchange). Sensitivity: 5% a year.
- **Benchmarks:** hold spot (the bar's benchmark, for both LO and LS); hold the perp long, paying funding (shown).
  Staked SOL: holding SOL plus about 5% a year (shown in the comparison, not tested).
- Taxes are not modelled; every sale is counted.

## 7. Nulls and the bar

There are 11 scored signal-coin pairs x 2 rules = **k = 22** tests; level **P < 0.05 / 22 = 0.00227**. A rule passes
only if **all** hold on the scored period:

1. Net yearly growth (CAGR) above holding's, and **P_ret < 0.00227**: paired circular block bootstrap of the weekly
   net log returns of rule and holding (weeks = consecutive 7-day chunks from the period start, the last one partial;
   blocks of 4 weeks; 10,000 resamples; seed 20261130); statistic = mean weekly log-return difference; one-sided,
   centred: P = (1 + #{d* - d >= d}) / 10,001.
2. Net Sharpe above holding's, and **P_sharpe < 0.00227**: the same bootstrap on the difference of weekly Sharpe
   ratios (mean / sd x sqrt(52), over 0).
3. **Random timing, P_rand < 0.00227**: 10,000 shuffles of the rule's own spells in the scored period (in-spells and
   out-spells, or long and short spells, each put in a random order and alternated from the same starting state:
   time in market, spell lengths and the number of trades are kept exactly, costs charged the same);
   P_rand = (1 + #{random total net log return >= the rule's}) / 10,001.

Verdict per rule: **pass** or **no evidence**. Every computed variant is reported with its numbers; non-frozen ones
get no verdict.

## 8. What gets reported (RESULTS.md, TABLES.md)

- **Raw predictive link** per signal and coin, in tuning and scored years separately: mean next-day and next-7-day
  spot return (from the decision close) and share of up days by the decile of x_t within its previous 365 days
  (ties split evenly); the top-decile minus the rest; Spearman correlation (descriptive; weekly returns overlap).
- **Rules (net):** CAGR, $2,000 at the end, Sharpe, worst drawdown (% and $ on $2,000), time in market (LO) or time
  short (LS), trades a year (each buy or sell counts one; a flip counts two), costs a year, funding paid a year (LS),
  CAGR without the best 1% of days (the rule's own best 1% set to zero, and the same for holding), each calendar
  year, the three P values and the verdict.
- **Sensitivities (shown, not tested):** trading a day late; cash at 5%; costs doubled; crowded = top 20% instead of
  top 10%.
- Comparison with holding BTC and SOL, staked SOL (~5% a year), and the memecoin rule (~-5% a trade); what it would
  take in practice with $700-$2,000; honesty (every variant, what was seen when); limits; sources; rerun commands.
- If anything passes: a sketch of a forward paper test (what to record, how long, the bar). Propose only.

## 9. Order of work and commits

1. This plan (commit). 2. `fetch.py` (Binance) and `fetch_etf.py` (Farside) download; `prepare.py` builds the daily
panel (in scratch); `checks.py` writes `checks.json` including the November funding rebuild check (commit).
3. `selftest.py`: the lag (a signal on day t moves the position on t+1), costs, funding sign, spell shuffle (keeps
time in market and trades), percentile window and bootstrap on synthetic data. 4. `fit.py` computes the tuning years
only (it cuts the panel at 2023-11-30 before computing anything) and writes `fit_results.json` and `frozen.json`
(commit before scoring). 5. `score.py` runs once on the scored period and writes `results.json`; `report.py` makes
the tables (commit with RESULTS.md).

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30, ~17:30 | Exposure note, not a change: checking the layout of Farside's BTC table printed its first two rows (Jan 11-12, 2024 flows by issuer). Flow data (the signal), not returns; nothing was changed because of it. | - |
| Nov 30, ~17:35 | Code only: scripts run with `python -I`, which drops the script's own folder from the import path, so each script adds it. | Yes. |
| Nov 30, ~17:40 | The funding rebuild follows Binance's current formula for any interval of N hours: (P + clamp(0.01% - P, -0.05%, +0.05%)) x N/8 (Binance FAQ https://www.binance.com/en/support/faq/360033525031 and its 2025-09-18 announcement). For 8-hour symbols this is section 2's formula unchanged. | Yes: no funding value had been read. |
| Nov 30, ~17:47 | Exposure note, not a change: checking file layouts printed one price (BTC spot's open on Nov 1, 2026) and the last funding settlement time in October's file. No return was computed. | - |
| Nov 30, ~17:50 | Farside rows are read only when the first cell is a date like "11 Jan 2024" (the ETH table has an extra header row with an empty first cell). Code only. | Yes: the flows had not been looked at. |
| Nov 30, ~17:52 | The November funding rebuild passed its check (Sep-Oct 2026, 182 settlements a coin: daily-sum correlation 0.995-0.998, median error 0.00016-0.00028 percentage points), so the scored period ends 2026-11-29 as planned. The October file ends at the 16:00 Oct 31 settlement, so the rebuild is used from 00:00 Nov 1 on. SOL's funding file shows 2- and 4-hour intervals at times; daily sums handle that. | - (a check, as planned) |
| Nov 30, ~19:28 | The background download stopped at its 2-hour limit with 94 open-interest files left; a resumed run fetched them (5,931 of 5,931). | Yes (download only). |
| Nov 30, ~19:30 | SOL's perpetual candles miss 5 days (Feb 26-28 and Apr 1-2, 2022: tuning years only, 0.2% of days, under the 1% data rule). Those days and the day after carry no return in the statistics. | Yes: seen in the checks before any return was computed. |
| Nov 30, 19:31 | Record, not a change: the tuning run, the frozen picks (commit faf1e37) and then the single scored run. Afterwards only report.py, TABLES.md and RESULTS.md were written. | - |
