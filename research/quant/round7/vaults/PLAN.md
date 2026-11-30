# Hyperliquid vaults (HLP and copy-trading vaults) against USDC lending: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** Does depositing USDC in a Hyperliquid vault beat lending USDC (~5% a year, Kamino) or staking SOL, on
months the rules were not chosen on, after the leader's profit share, lock-ups and the vaults that blew up or closed?
Two ways in: (1) HLP, the exchange's own market-making vault, bought and held; (2) user vaults picked the way a
beginner would, from the vault list, every month.

**What had been seen when this was written (16:00 UTC).** Hyperliquid's docs (vault rules, fees, API). A metadata
probe (probe.py, probe_grid.py): the vault list holds 9,480 vaults (6,438 closed, 3,042 open; 1 parent = HLP and its
7 children; creation dates Feb 2023 to Nov 2026); current deposits (TVL) by size; vaultDetails' field names; and the
timestamps of the history points for HLP and 10 random vaults. No pnl, apr, return or anything computed from pnl was
printed or read. Round 4's results (research/quant/round4/beyond/RESULTS.md) were read in full.

Not covered: liquidity pools (another agent, research/quant/round6/lp/), the carry trade, loops, JLP (round 4).

## 1. Data (public, keyless, ~1 request a second, User-Agent "research-script/1.0")

| What | Source | Notes |
|---|---|---|
| The vault list (all vaults, open and closed): address, name, leader, creation time, isClosed, current TVL, current apr, pnl summaries | `GET https://stats-data.hyperliquid.xyz/Mainnet/vaults` (the list the app uses) | 9,480 vaults on Nov 30 |
| Each vault's history: account value and cumulative pnl (`portfolio` windows day/week/month/allTime), leaderCommission, isClosed, allowDeposits, relationship | `POST https://api.hyperliquid.xyz/info {"type":"vaultDetails","vaultAddress":...}` for **every** vault in the list (weight 20, so <= 60 a minute) | allTime points are **weekly** for younger vaults and **every 14 days** for older ones (the series is thinned as it grows); the "month" window has points every ~1-24 h for the last 31 days only |
| USDC lending | Kamino main-market USDC reserve, daily (round 4's source and its `lending_monthly.csv` for Nov 2024 - Nov 2026); earlier months fetched from the same API (`api.kamino.finance/kamino-market/7u3H.../reserves/D6q6.../metrics/history`) where it has them, else 5% a year flat | the bar's benchmark |
| JitoSOL in dollars | DefiLlama `coins.llama.fi/chart/solana:J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn` daily | context only |
| Rules, fees, lock-ups | Hyperliquid docs (vaults, fees, API), read Nov 30 2026 | quoted with URLs |
| Incidents (HLP, vaults), who may use Hyperliquid | news and Hyperliquid's own posts/terms, by web search | R (reported) |
| Context: other vault products (Drift insurance fund and vaults, others) | only keyless public histories (e.g. DefiLlama `yields.llama.fi`) | C (claims) |

Raw downloads go to the scratch folder (one new empty folder per source), never into the repo, and are deleted at the
end. Survivorship: the list keeps closed vaults (isClosed = true), so a vault that blew up and closed is in the data;
check 2 below tests this.

## 2. Definitions (fixed now)

**A vault's return between two history points** i-1 and i (allTime window, account value AV, cumulative pnl P):
- pnl in the interval dP = P_i - P_{i-1}; net deposits F = (AV_i - AV_{i-1}) - dP.
- **Closure / emptied:** if AV_i < 1% of AV_{i-1} (everyone withdrew or the vault closed), r = dP / AV_{i-1} (the
  remaining depositors were in until the end).
- **Otherwise Modified Dietz:** r = dP / (AV_{i-1} + 0.5 F) (deposits and withdrawals assumed mid-interval), with
  the denominator floored at 0.25 x max(AV_{i-1}, AV_i).
- If that denominator is under $10 (an empty vault), r = 0. r is floored at -100%. Counts of each guard are reported.
- The vault's growth index is the running product of (1 + r). A depositor's share of a vault grows exactly with this
  index (gross of the profit share).

**Value at a date between points:** log-linear interpolation of the index between the surrounding points (constant
growth inside an interval). The index is never read past a vault's last point (held flat).

**Monthly calendar.** Rebalances at 00:00 UTC on the 1st of each month. The holding return of vault v in month m is
index(next 1st) / index(this 1st) - 1.

**What is known at a rebalance date t** (no look-ahead): only history points with timestamp <= t.
- TVL(t) = AV at the last point <= t. Age(t) = t - creation time (list's createTimeMillis).
- Trailing W-day return (W = 30 or 90): index(last point <= t) / index(last point - W days) - 1, both from points
  <= t (interpolated inside). The window must be covered by the vault's history (age >= W).
- Eligible at t: a user vault (not HLP or its children), age >= the minimum, TVL(t) >= the minimum, and not emptied
  (TVL(t) >= the minimum already excludes closed vaults).

**Net return to a depositor (user vaults):** the leader takes **10% of profits** when you withdraw (docs). Withdrawing
every month: net = r - 0.10 x max(r, 0). HLP has no fee or profit share.

**Costs.** Getting USDC onto Hyperliquid and back once (swap, bridge, Hyperliquid's $1 withdrawal fee) is taken as
**0.6% a year (0.05% a month)**, charged to every Hyperliquid strategy in every test; moving between vaults inside
Hyperliquid is free. Kamino lending is charged nothing (selling SOL for USDC is common to both). Slippage when a
withdrawal forces a vault to close positions is inside the vault's pnl. Taxes are not modelled.

**Lock-ups (docs):** user vaults 1 day, HLP 4 days. A monthly hold is longer than both, so they cost nothing here;
they matter for getting out in a hurry (reported in words).

**Cash:** money not placed (fewer eligible vaults than N) earns 0.

## 3. Strategies and variants (k = 5 scored)

| Id | Strategy | Parameters | Chosen how |
|---|---|---|---|
| **HLP** | Deposit in HLP once, hold | - | fixed |
| **B** (beginner, "sort by APR") | Each month, equal parts in the top 5 user vaults by trailing 30-day return (the app's APR is a current number only, so its history can't be rebuilt; the trailing 30-day return stands in for it: check 4) | age >= 30 days, TVL >= $100k | fixed now, not tuned |
| **P** (beginner, "the biggest") | Each month, equal parts in the 5 largest user vaults by TVL | age >= 30 days | fixed now, not tuned |
| **T30** | Each month, top N by trailing 30-day return | N in {3, 5, 10}, min age in {30, 90, 180} days, min TVL in {$10k, $100k, $1M}: 27 versions | best on the training months |
| **T90** | Each month, top N by trailing 90-day return | same 27 versions (age >= 90 needed anyway) | best on the training months |

**Selection on the training months:** the highest compound net return (net of profit share and the 0.05% monthly
cost). Ties within 0.5 points a year go to the larger minimum TVL, then the larger N (less risky). The two winners go
in `frozen.json`, committed before any test month is computed. All 54 grid versions are reported for the training
months; only the frozen ones are scored.

**Benchmarks.**
- **USDC lending (the bar):** Kamino's USDC supply rate, month by month (APY averaged over the month, as monthly
  growth (1 + APY)^(1/12) - 1).
- **The random-pick null (the bar):** in each month, N vaults drawn at random from the same eligible set as the rule
  (same age and TVL filters; for P, the eligible set is age >= 30 days and TVL >= $100k). Its expected net return is
  the equal-weight average of every eligible vault's net return that month; that series is the null in the test.
  10,000 simulated random-pick paths are also run to show the spread (where the rule falls among them, and how often a
  random pick lost >20%).
- **JitoSOL in dollars** and **HLP** are shown next to every user-vault rule (not part of the bar).

## 4. Time split

- **Training (choices only):** rebalances from the first month-start with at least 20 vaults eligible under the
  loosest filter (age >= 30 days, TVL >= $10k) to **Nov 1, 2025** (holding through Nov 30, 2025). In training mode
  every history is cut at Dec 1, 2025 00:00 UTC before anything is computed, so no test data enters.
- **Test (scored once): the latest 12 months, Dec 1, 2025 to the last history point (Nov 30, 2026, ~16:00 UTC).** 12
  monthly holds (the last ~30.7 days).
- HLP's whole history (May 2023 on) is shown month by month as description; its test is on the same 12 months.

## 5. The bar (fixed now)

k = 5 (HLP, B, P, T30, T90); level **P < 0.05 / 5 = 0.01**. On the 12 test months, net monthly returns:
1. **Beats USDC lending:** the mean of (strategy - Kamino USDC) monthly differences > 0.
2. **Beats the random-pick null** (user-vault rules only): the mean of (rule - null) monthly differences > 0.

P for each = a paired circular block bootstrap of the monthly differences (blocks of 3 months, 10,000 resamples,
seed 20261130), one-sided, centred on the observed mean: P = (1 + #{mean* - mean >= mean}) / 10,001.
**A user-vault rule passes only if both P < 0.01; HLP passes if test 1 has P < 0.01.** Everything is reported
whatever the outcome. With 12 months the test has little power: "no evidence" is not "proven worse".

## 6. What gets reported (RESULTS.md)

For each strategy, on the test year and on the training months: yearly (compound) return, worst month, worst drawdown
(month-end values; HLP also on its 1-2-week points), how often a picked vault lost more than 20% in its month, picked
vaults that closed during the month and that are closed now, and dollars on $2,000. HLP: month by month since it
opened, worst months, incidents with dates and losses (JELLY of Mar 2025 and any others found), lock-up. Plus: the
eligible universe each month (how many vaults, how many later closed), the comparison with USDC lending, staking SOL
(JitoSOL) and the memecoin rule (~-5% a trade, the figure from the brief; no bot data is opened), risks in plain words,
and how it would be done in practice (described, not done). If something passes: a forward paper test, proposed only.

## 7. Checks (written to `checks.json`; no returns printed before the training run)

1. Every listed vault's details downloaded (failures counted); the list's isClosed equals the details' isClosed.
2. Survivorship: closed vaults are in the list (count); vaults named in news as blown up or closed are looked for by
   address or name; creation dates have no gaps of a month or more after Nov 2023.
3. **Method accuracy:** for each vault with AV >= $10k, its return over the "month" window's span computed from the
   1-24-hour points against the same span from the allTime points (same formula). Only error statistics are printed
   (median and 90th percentile of the absolute difference), not returns or names. **Data rule:** if the median absolute
   error for vaults >= $100k exceeds 1 point a month, stop, find out why, and log any fix as an amendment.
4. The APR stand-in: rank correlation between the list's current apr and the trailing 30-day return for open vaults
   with TVL >= $10k (one number).
5. HLP: the parent's account value against the list's TVL (is the history the whole of HLP, children included?).

## 8. Rules of the house

No account, wallet, login, key or deposit; public keyless sources only, gently. Nothing about memecoins or the bot's
data is opened. Scripts and small results are committed; raw downloads are not. Commit order: this plan, then
`frozen.json` after training, then the test results.

## Amendments

| Time (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Nov 30 19:02 | **Amendment 1 (check 3 failed the data rule).** checks.py found a median error of 1.13 points a month for vaults >= $100k (limit 1.0; p90 6.7). diag_check3.py split it: the return formula between a vault's own history points errs by a median 0.20 points (p90 1.25, signed mean -0.03): the fault is interpolating to calendar dates between points (median 1.46 points), not the formula or the deposits. **Fix:** no interpolation anywhere. A month's hold runs from the vault's first history point at or after the rebalance date to its first point at or after the next one (still no look-ahead: the signal uses points <= the rebalance date); the trailing W-day return runs from the first point at or after (last point <= t) - W days to that last point. Holds therefore last 4-6 weeks for vaults on a two-week grid, but chain with no gaps or overlaps. In training the last month ends at the last point before Dec 1, 2025 (nothing later exists); in the test the last month ends at each vault's live point recorded during the download (Nov 30, 15:55-18:58 UTC), so the test reads histories uncut. Benchmarks keep calendar months. | Yes: only the error statistics of check 3 and its split had been read; no strategy, vault or HLP return, ranking or training result |
| Nov 30 19:04 | **Amendment 2 (a bug found in the first training run).** The closure branch of the return formula (AV falls below 1% of its start) was not floored, so when a vault lost more than its starting value (new deposits lost too) the growth index went negative: 147 vaults, training months alone. diag_train.py showed the extreme intervals themselves are real (e.g. a $5.6M vault losing $5.4M in a week; 1% of intervals of $1M+ vaults lose over 94%). **Fix:** every interval, closures included, is floored at -99.99% (not -100%), so the index stays positive, a hold across a wipe-out reads -99.99%, and a vault refilled after a wipe-out keeps a usable history for later depositors (before, it dropped out). The first training run's frozen choice (T30: top 5, age 90, $10k; T90: top 3, age 90, $10k, 105% a year in training) is discarded; training is rerun with the fix and frozen.json written from the rerun. | No: the first training run's results (training months only, to Nov 2025) had been read. No test-year return had been read |
| Nov 30 ~19:06 (corrected; first typed as 19:10. The training runs were at 19:02:58, 19:04:53, 19:07:11 and 19:09:09, frozen commit 19:10:03, scoring 19:10:07) | **Amendment 3 (an artefact found in the second training run).** Reading the training picks by eye (inspect_picks.py, inspect_raw.py) showed one-month gains of +1,383% and +915% coming from intervals where a near-empty vault ($1.6k at both ends) booked $46k of pnl on money deposited and withdrawn inside the interval; the 0.25 x max(AV) floor then divided by ~$500 (+9,045% for one interval). **Fix:** when the Dietz denominator falls under that floor, and in closures, the denominator is max(AV_{i-1}, AV_i, abs(F)) (the capital was at least what left). The $1M+ intervals' distribution is unchanged (their extremes are real); the artefact interval becomes +101%. Training is rerun and frozen.json written from this third run; the second run's choice (T30: top 10, age 90, $10k; T90: top 3, age 90, $10k, 164% a year in training) is discarded. | No: the training results (training months only) had been read. No test-year return had been read |
| Nov 30 ~19:08 (corrected; first typed as 19:16) | **Amendment 3, revised (it overreached).** The third training run (B -63% a year, its null -64%) was checked with diag_amend3.py: of the 51 changed intervals of $100k+ vaults, the trigger (below 0.25 x max(AV_{i-1}, AV_i)) also caught genuine growth with no withdrawals ($241k to $1.34M on $1.1M of pnl, net flow -$20k: +483% by Dietz), and the closure change shrank ordinary closures' gains (dP / AV_{i-1} is right when nothing came in). **Final rule:** closures keep the plan's dP / AV_{i-1}; the capital floor applies only when the Dietz denominator is under 0.25 x AV_{i-1}, which needs net withdrawals over 1.5x the start value (impossible without money that came and went inside the interval), and is then max(AV_{i-1}, AV_i, abs(F)). **Sensitivity (not scored), fixed now:** score.py also reports every strategy under the plan's original floor (FORMULA "registered", with amendment 2's floor), so the reader sees how much rides on these few intervals. frozen.json comes from the fourth training run, with this rule. | No: three training runs' results (training months only) had been read. No test-year return had been read |
