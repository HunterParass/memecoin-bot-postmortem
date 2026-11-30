# Crowded positioning (funding, open interest, futures premium, ETF flows) as a timing signal for BTC, ETH and SOL

Round 8, Nov 30, 2026. Plan: PLAN.md (committed before any data was downloaded). All tables: TABLES.md.

## The answer

1. **No.** None of the 22 rules beat just holding after costs on the 3 years they weren't tuned on (Dec 2023 -
   Nov 2026). The closest had about a 1-in-10 chance of being luck; the bar was 1 in 440 (P < 0.0023).
2. **"Crowded" mostly meant "still going up", not "crash next".** After funding jumped or the futures premium hit a
   yearly high, the next week was usually *better*, not worse. SOL rose 6.7% in the week after a rich premium, against
   about 0% otherwise. So stepping aside cost money: that SOL rule turned $2,000 into **$835**; holding SOL made
   **$2,408**.
3. **Open interest jumping while price rises came closest, on two coins only.** It left ETH at **$2,038** instead
   of $1,614, and SOL at **$2,617** instead of $2,408. But BTC ended at **$2,959** instead of **$3,182**. All within
   luck (P 0.10 to 0.65).
4. **Costs and funding sink these rules.** Switching in and out cost 1-7% a year. Being long the perpetual cost
   about 7% a year in funding: $2,000 of BTC became **$2,557** on the perp against **$3,182** on spot. 10 of the 11
   long/short perp rules lost to holding (the 11th, open interest on ETH, within luck).
5. **ETF flows didn't help either:** the BTC rule made -5.8% a year against +2.1% for holding (from Jul 2024). A
   free multi-year history of liquidations doesn't exist, so that idea couldn't be tested.

**What it means for the owner:** the papers say heavy leverage builds up before some crashes. But in 2020-2026
traders piled in mostly during rallies that kept going, so sitting out when it looked "crowded" missed
gains. And BTC's whole 3-year gain sat in a handful of days: take away its best 11 days out of 1,095 and +17% a year
becomes -16% a year. A rule that sits out on signals risks missing exactly those days. Holding BTC (or staked SOL)
stayed the simple winner, as in the dozen tests before this one.

**Next action for you: none.**

## The verdict and the key numbers

Scored once, Dec 1, 2023 - Nov 29, 2026 (ETF rules from their first signal day). Net of costs; holding is spot
with no costs. LO = hold the coin, or cash while "crowded". LS = long the perpetual, or short it while "crowded",
paying or receiving the real funding. The pass bar needs all three P values below 0.0023 and both a higher yearly
return and a higher Sharpe than holding.

| Signal (frozen pick) | Coin | Scored from | Hold: yearly, $2,000 becomes, worst drop | Long-only rule | Trades a year | Long/short perp rule | P (LO): return / Sharpe / random | P (LS) | Pass? |
|---|---|---|---|---|---|---|---|---|---|
| Funding jump (H=1,kind=change) | BTC | 2023-12-01 | +16.7%, $3,182, -53% | +13.9%, $2,952, -45% | 46 | +8.7%, $2,567, -36% | 0.61 / 0.60 / 0.23 | 0.65 / 0.64 / 0.21 | no |
| Funding jump (H=1,kind=change) | ETH | 2023-12-01 | -6.9%, $1,614, -68% | -13.9%, $1,276, -74% | 49 | -23.7%, $890, -80% | 0.73 / 0.78 / 0.55 | 0.77 / 0.77 / 0.53 | no |
| Funding jump (H=1,kind=change) | SOL | 2023-12-01 | +6.4%, $2,408, -76% | -9.3%, $1,493, -82% | 43 | -27.4%, $766, -88% | 0.83 / 0.85 / 0.74 | 0.86 / 0.84 / 0.74 | no |
| Open interest build-up (H=1,N=7) | BTC | 2023-12-01 | +16.7%, $3,182, -53% | +14.0%, $2,959, -50% | 20 | +5.6%, $2,356, -50% | 0.65 / 0.65 / 0.41 | 0.76 / 0.76 / 0.40 | no |
| Open interest build-up (H=1,N=7) | ETH | 2023-12-01 | -6.9%, $1,614, -68% | +0.6%, $2,038, -65% | 19 | +2.5%, $2,156, -65% | 0.10 / 0.10 / 0.12 | 0.21 / 0.19 / 0.11 | no |
| Open interest build-up (H=1,N=7) | SOL | 2023-12-01 | +6.4%, $2,408, -76% | +9.4%, $2,617, -76% | 21 | +6.1%, $2,387, -77% | 0.39 / 0.41 / 0.27 | 0.51 / 0.51 / 0.27 | no |
| Rich perp premium (H=1,kind=avg7) | BTC | 2023-12-01 | +16.7%, $3,182, -53% | +14.8%, $3,028, -50% | 7 | +7.1%, $2,458, -50% | 0.60 / 0.58 / 0.43 | 0.68 / 0.68 / 0.39 | no |
| Rich perp premium (H=1,kind=avg7) | ETH | 2023-12-01 | -6.9%, $1,614, -68% | -4.5%, $1,742, -68% | 8 | -7.1%, $1,602, -68% | 0.43 / 0.46 / 0.40 | 0.53 / 0.53 / 0.35 | no |
| Rich perp premium (H=1,kind=avg7) | SOL | 2023-12-01 | +6.4%, $2,408, -76% | -25.3%, $835, -77% | 7 | -51.8%, $224, -90% | 0.94 / 0.95 / 0.98 | 0.94 / 0.95 / 0.98 | no |
| Big ETF inflows (H=7) | BTC | 2024-07-05 | +2.1%, $2,104, -53% | -5.8%, $1,733, -49% | 11 | -16.5%, $1,297, -50% | 0.74 / 0.76 / 0.70 | 0.77 / 0.78 / 0.67 | no |
| Big ETF inflows (H=7) | ETH | 2025-01-15 | -29.9%, $1,027, -68% | -31.0%, $998, -62% | 10 | -37.6%, $826, -65% | 0.57 / 0.67 / 0.79 | 0.66 / 0.68 / 0.79 | no |

**Without the best 1% of days** (each series loses its own 11 best days): holding BTC goes from +16.7% to -16.0% a
year, ETH from -6.9% to -43.7%, SOL from +6.4% to -34.4%. The rules fare about the same (for example the
open-interest rule: BTC -18.0%, ETH -39.1%, SOL -31.0%). A few big days carry everything, and no signal here found
them in advance.

**Costs, a year:** the funding-jump rules switched 43-49 times a year (6-7% a year in costs on spot); the
open-interest rules about 20 times (3%); the premium and ETF rules 7-11 times (1-1.6%). Holding the perp long paid
about 7.3% a year in funding on BTC and ETH and 5.3% on SOL (11.9-13.6% in 2024, 3% or less in 2026).

## The raw predictive link

"Crowded" = above the 90th percentile of its own previous 365 days (open interest: and price up over the same 7 days).
Mean spot return of the next day and the next 7 days, after crowded closes and after all other closes. The full
decile tables (10 rows per signal, both periods) are in TABLES.md section 4.

| Signal | Coin | Tuning years: next day, crowded / other | next week, crowded / other | Scored years: next day, crowded / other | next week, crowded / other | Rank correlation, scored (day / week) |
|---|---|---|---|---|---|---|
| Funding jump | BTC | +0.4% / +0.2% (78 days) | +3.0% / +1.1% | -0.1% / +0.1% (104 days) | 0.0% / +0.5% | +0.01 / -0.05 |
| Funding jump | ETH | +0.4% / +0.3% (102 days) | +1.9% / +1.9% | +0.1% / 0.0% (124 days) | +1.1% / +0.1% | -0.02 / -0.05 |
| Funding jump | SOL | +0.6% / +0.3% (55 days) | +7.9% / +2.3% | +0.4% / +0.1% (108 days) | +1.7% / +0.6% | +0.01 / +0.04 |
| Open interest build-up | BTC | -0.7% / +0.1% (50 days) | -2.4% / +0.2% | 0.0% / +0.1% (63 days) | -0.7% / +0.5% | -0.04 / -0.06 |
| Open interest build-up | ETH | -0.2% / +0.1% (36 days) | +0.4% / +0.7% | -0.5% / +0.1% (60 days) | -1.9% / +0.4% | -0.04 / -0.05 |
| Open interest build-up | SOL | +1.1% / +0.2% (20 days) | +5.0% / +1.7% | -0.2% / +0.1% (62 days) | -0.3% / +0.7% | +0.01 / +0.01 |
| Rich perp premium | BTC | +0.4% / +0.1% (133 days) | +1.7% / +1.2% | +0.1% / +0.1% (101 days) | +2.1% / +0.3% | +0.01 / 0.00 |
| Rich perp premium | ETH | +0.6% / +0.2% (158 days) | +4.6% / +1.5% | -0.1% / +0.1% (98 days) | +1.5% / +0.1% | +0.01 / +0.03 |
| Rich perp premium | SOL | +0.9% / +0.3% (75 days) | +2.1% / +2.9% | +1.1% / 0.0% (103 days) | +6.7% / +0.1% | +0.01 / 0.00 |
| Big ETF inflows | BTC | no tuning years | - | -0.2% / +0.1% (83 days) | +0.7% / +0.2% | +0.02 / +0.05 |
| Big ETF inflows | ETH | no tuning years | - | -0.3% / 0.0% (71 days) | +0.7% / -0.4% | +0.01 / +0.16 |

Read: the rank correlations are all small, -0.06 to +0.05 (a perfect predictor would be -1 or +1), except ETF
flows on ETH over a week (+0.16: inflows were followed by gains). Crowded funding and premium closes were followed by
a *better* next day or week than other closes in 10 of 12 comparisons in the tuning years and 8 of 12 in the scored
years: momentum, the opposite of the crowding idea. Open-interest build-ups on BTC and ETH were followed by slightly
weaker days and weeks in both periods, the one link that pointed the expected way twice; but it is small (a fraction
of a percent a day, on 5-6% of days), it did not hold for SOL, and it was not enough to beat holding after costs.

## How it was done

- **Question and rules fixed first** (PLAN.md, commit ed11215 at 17:27 UTC, before any download). Four signal
  families (liquidations dropped: no data), each turned into two rules (long-only spot, long/short perpetual) on each
  coin: k = 22 tests, bar P < 0.05/22.
- **Data:** Binance's public archive (spot and USD-M perpetual daily candles, every funding settlement since 2020,
  5-minute open-interest files since Sep 2020 for BTC and Dec 2021 for ETH and SOL, 1-minute premium index) and
  Farside's US spot-ETF flow tables. About 6,900 files at about one request a second. November 2026's funding is not
  archived yet, so it was rebuilt from the premium index with Binance's formula; checked first on Sep-Oct 2026
  (correlation of daily sums 0.995-0.998), as the plan required.
- **Only what was known at the decision:** decisions at each UTC day's close, using that day's closes, the funding
  settled up to 00:00, open interest from 23:55, and ETF flows up to the day before (Farside fills late).
- **"Crowded"** = the signal above its own 90th percentile of the previous 365 days. The rule steps aside (or goes
  short) for the next H days.
- **Tuning (to Nov 30, 2023):** for each family, 4 variants (level or change, 1 or 7 days, and similar), one pick
  for all three coins by the best average gain in Sharpe over holding. In tuning, every funding and premium variant
  *lowered* the Sharpe (by 0.15-0.61); only one open-interest variant was slightly better than holding (+0.02). The
  frozen picks (commit faf1e37, 19:31 UTC): funding change, 1 day; open interest over 7 days, 1 day; premium 7-day
  average, 1 day; ETF flows fixed in advance (5-day sum, 7 days; no tuning years exist).
- **Scored once** (19:31 UTC) on Dec 1, 2023 - Nov 29, 2026. Three tests per rule: a paired block bootstrap over
  weeks (4-week blocks, 10,000 resamples) for the return gap and the Sharpe gap, and 10,000 random re-orderings of
  the rule's own in/out spells (same time in market, same number of trades).
- Costs: spot 0.15% a side (0.10% fee + 0.05% slippage); perps 0.10% a side plus the real funding. Cash earns 0.

## Sensitivities (shown, not tested; TABLES.md section 3)

- **Acting a day late** swings results a lot: the BTC funding rule goes from +13.9% to -4.3% a year, the ETH
  open-interest rule from +0.6% to +4.3%. Big swings from a one-day shift are a sign of noise, not of an edge.
- **Cash earning 5% a year** adds 0.3-0.9 points a year to the long-only rules (they are out only 5-20% of the
  time). **Doubling costs** costs the funding rules 6-10 points a year. **"Crowded" = top 20%** instead of top 10%
  made 16 of the 22 rules worse.
- Among the 76 rule variants computed on the scored years (TABLES.md section 6), the best non-frozen one was the
  funding-change rule with a 7-day step-aside on BTC (+23.6% a year against +16.7%). It ranked 3rd of 4 in tuning
  (Sharpe 0.33 below holding), so it would not have been picked; one good result out of 76 tries is what luck gives.

## Compared with what the owner can do instead (on $2,000, Dec 2023 - Nov 2026)

| Choice | Yearly | $2,000 becomes | Worst drop |
|---|---|---|---|
| Hold BTC | +16.7% | $3,182 | -53% |
| Hold SOL, staked (about 5% a year on top) | about +11.7% | about $2,790 | -76% |
| Hold SOL, unstaked | +6.4% | $2,408 | -76% |
| Best long-only positioning rule on BTC (premium) | +14.8% | $3,028 | -50% |
| Best long-only rule on SOL (open interest), unstaked | +9.4% | $2,617 | -76% |
| Hold ETH / the open-interest rule on ETH | -6.9% / +0.6% | $1,614 / $2,038 | -68% / -65% |
| The memecoin bot's rule (about -5% a trade) | - | $100 a trade loses about $5 | - |

## What it would take in practice with $700-$2,000 (no country assumed)

- **Long-only rules:** a spot account, and a look at funding or open interest (free on the big exchanges' own pages)
  right after 00:00 UTC every day; acting a day late changed the results by up to 18 points a year. The
  open-interest rule traded about 20 times a year: at 0.15% a side that is about $3 a trade on $2,000 (about $1 on
  $700), about $60 a year. Each sale may be a taxable event.
- **Perpetual rules:** a derivatives account (not offered to residents of some countries), funding paid every 8 hours
  (about 7% a year for a long in these years: about $146 a year on $2,000), and a short at 1x can be wiped out if the
  price doubles. All of them did worse than plain holding.
- None is worth doing: no rule beat holding by more than luck, and holding needs no daily check.

## Honesty: what was tried and seen, and when

- **Before the plan:** only listings of which files exist, Farside page sizes, and the literature. Known from round
  6 (research/quant/round6/altmom and trend, "The answer" sections): holding BTC Dec 2023 - Nov 2026 made about +14%
  a year and SOL about +4%. General knowledge to mid-2026 includes the big crashes (May 2021, 2022, Aug 2024, Oct
  10, 2025).
- **Exposure notes (PLAN.md Amendments):** checking file layouts printed Farside's first two BTC rows (Jan 2024
  flows) and one BTC price (the Nov 1, 2026 open). Neither changed anything.
- **Tuning results were seen before scoring, by design.** They already showed crowding followed by gains for funding
  and the premium. The plan fixed the direction (crowded = step aside), and it was not changed.
- **Scored once.** After the scoring run, only the tables and this text were written; no rule, parameter or period
  changed. Variants: 38 signal variants (12 a coin + 2 ETF) x 2 rules = 76 rule variants computed on the scored
  years; 22 frozen ones tested; 4 sensitivities each, not tested.
- Amendments (all in PLAN.md, all before the data they touch were read): the import path for `python -I`; Binance's
  current funding formula for any settlement interval; the Farside row filter; the November funding rebuild passed
  its check; SOL's perpetual candles miss 5 days in 2022 (tuning years only, 0.2%), left out of the statistics.
- Nothing about memecoins, pump.fun or the owner's bot was opened. No secrets were read.

## Limits

- **One exchange's positioning.** Funding, open interest and the premium are Binance's (the largest venue). CME,
  OKX, Bybit and on-chain perpetuals were not included.
- **Few crowded days.** "Crowded" was 5.5-11% of days: about 60-125 crowded closes a signal in the scored years. Three years
  can't separate a small real edge from luck; the P values say so.
- **One direction tested.** The rules step aside when crowded, as the hypothesis says. The data hint at the opposite
  (momentum), but testing that now would mean testing on years already seen.
- **ETF flows** are Farside's fast estimates ("likely to contain errors", in their words); ETH's ETF rule was scored
  on 22 months only. A one-day lag was assumed for publication.
- **Liquidations** were not tested: Binance's only free archive covers coin-margined contracts from Jun 2023 to Oct
  2024 (16 months), as one-per-second snapshots; Bybit's public archive has none; the live APIs refuse this machine.
- November 2026 funding is rebuilt (checked against two real months: median error 0.0002 percentage points).
- Execution at the daily close is assumed (with slippage); taxes are not modelled.

## Sources

Literature (read Nov 30, 2026):
- Schmeling, Schrimpf and Todorov, "Crypto carry", BIS Working Paper 1087 (Apr 2023, rev. Oct 2025),
  https://www.bis.org/publ/work1087.htm (abstract level; the PDF was not reachable from here): the futures-spot
  carry reflects leveraged demand; a high carry predicts future crashes.
- He, Manela, Ross and von Wachter, "Fundamentals of Perpetual Futures", arXiv 2212.06888 v7 (Sep 2026),
  https://arxiv.org/abs/2212.06888 : perp-spot gaps shrank over time; past returns predict bigger gaps (extrapolative
  leverage demand).
- Christin, Routledge, Soska and Zetlin-Jones, "The Crypto Carry Trade" (Aug 2022),
  https://www.andrew.cmu.edu/user/azj/files/CarryTrade.v1.0.pdf : long demand drives perp volume; short-perp,
  long-spot earned Sharpe 7-10 in sample.
- Borri, Liu, Tsyvinski and Wu, "Cryptocurrency as an Investable Asset Class: Coming of Age", arXiv 2510.14435
  (Feb 2026), https://arxiv.org/abs/2510.14435 : the carry trade's Sharpe fell after 2024 and turned negative in 2025.
- FalconX, "What can spot ETF flows tell us about the trajectory of Bitcoin prices?" (Oct 2024),
  https://falconx.io/newsroom/what-can-spot-etf-flows-tell-us-about-the-trajectory-of-bitcoin-prices-a-preliminary-statistical-investigation
- DWF Labs on ETF flows following price, as reported by Cointelegraph,
  https://cointelegraph.com/news/bitcoin-etf-flows-follow-price-trends-dwf-labs
- K33 Research on leverage build-ups, via The Block (Nov 2025),
  https://www.theblock.co/post/379464/bitcoin-derivatives-market-forming-dangerous-setup-as-hopes-of-swift-bounce-fuel-rapid-leverage-climb-k33
- CryptoQuant on funding extremes,
  https://cryptoquant.com/insights/quicktake/67a56023f554423ca5c82592-Monitoring-Binance-Funding-Rates-Will-Bitcoin-Rebound-After-Extreme-Fear
- Binance, "Introduction to Binance Futures Funding Rates", https://www.binance.com/en/support/faq/360033525031

Data:
- Binance public data, https://data.binance.vision (spot/monthly and daily klines; futures/um klines, fundingRate,
  metrics, premiumIndexKlines; futures/cm liquidationSnapshot listing only).
- Farside Investors, https://farside.co.uk/bitcoin-etf-flow-all-data/ and
  https://farside.co.uk/ethereum-etf-flow-all-data/ (public, no login; robots.txt allows all).

## Files and how to rerun

In research/quant/round8/positioning/: PLAN.md (plan and amendments), RESULTS.md (this), TABLES.md (all tables),
common.py (polite HTTP, paths), fetch.py and fetch_etf.py (downloads), prepare.py (daily panel, November funding
rebuild), checks.py and checks.json (data checks), engine.py (signals, rules, costs, bootstrap, random timing),
selftest.py (engine checks on made-up data), fit.py with fit_results.json and frozen.json (tuning years only),
score.py with results.json (the scored run), report.py (TABLES.md).

```
cd research/quant/round8/positioning
PY=/home/user/ClaudeBot/.venv/bin/python
$PY -I fetch.py small && $PY -I fetch.py metrics && $PY -I fetch_etf.py   # about 2 hours, ~6,900 requests
$PY -I prepare.py && $PY -I checks.py && $PY -I selftest.py
$PY -I fit.py && $PY -I score.py && $PY -I report.py
```

Raw downloads went to the session's scratch folder (r8positioning/) and were deleted afterwards. Farside's live page
will have changed since; the end day is fixed in code at 2026-11-29.
