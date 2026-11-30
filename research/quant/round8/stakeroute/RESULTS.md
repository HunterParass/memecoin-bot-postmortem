# Results: which way of staking SOL paid the most, and does rotating by recent yield beat JitoSOL? (round 8)

## The answer

1. **All the big ways of staking paid about the same: 5-7.5% a year in SOL.** Over the last two years
   (Dec 2024 - Nov 2026) JitoSOL turned 10 SOL into **11.35 SOL**. The best big LST, jupSOL, made **11.53 SOL**; the
   worst, bnSOL, **11.23 SOL**. That whole spread is **0.3 SOL on 10 SOL over two years**.
2. **"Hold the big LST with the best recent yield" passed the test, but it is worth very little.** The rule made one
   switch (JitoSOL to jupSOL on Dec 2 2024) and ended **+0.17 SOL ahead on 10 SOL over two years** (+0.12 in year 1,
   +0.04 in year 2). It beat 99.4-99.8% of random picks. Today the gap is about **+0.04 SOL a year on 10 SOL (~$3)**.
3. **The ranking of LSTs barely changes.** An LST that out-earned the others over the last 90 days kept doing so over
   the next 90 days almost every time. So there is nothing to "rotate": you pick once and hold.
4. **Native staking with a big validator is a coin flip against JitoSOL, and has a trap.** The best public validator
   (0% fees) made **11.47 SOL**, the median **11.34**, the same as JitoSOL. But 21 of the 50 biggest pay outsiders
   **nothing** (100% commission), 2 raised their commission to 100% a month after Dec 1 2024, and 2 shut down. Moving
   to the top validator every month (test 4) gained only **+0.02 SOL** and failed.
5. **None of this changes much in dollars.** SOL fell from $238 to $71 in these two years. Staking added +13.5% in
   SOL; it could not stop the dollar loss (10 SOL: $2,376 then, $810 now staked, $714 unstaked).

**What it means for the owner.** Staking idle SOL is still the right call, and which big LST you hold matters only a
little. If you hold JitoSOL, jupSOL would have paid about 0.4-1.3 points a year more; on 10 SOL that is 0.04-0.12 SOL
a year. Native staking only pays if you pick a 0%-fee public validator and check it now and then.

**Next action for you: none.** Something did pass, so a 6-month forward paper record is proposed below (no money,
nothing to install); say "yes" only if you want it.

## How it was done

- **Plan first.** PLAN.md was committed at 22:08 UTC (aab3c5d) before any value or reward history was downloaded.
  The LST choices (costs, variant 3's window and margin, variant 5's picks) were frozen on the fit period only
  (e3210c9, 22:11), then the LST tests were scored once (771f055, 22:12). The 50 validators were fixed by size before
  any reward was read (dc247d5, 22:22); after one amendment (below) the native test was scored once (462b7fa, 22:53).
  Four amendments are in PLAN.md's table, all before the data they touch was read.
- **Not blind on one point, said in the plan:** round 4 had already reported that JitoSOL earned less than mSOL, INF
  and jupSOL in 2024-2026. That is why each rule also had to beat random picks among the same LSTs.
- **LST value (SOL per token), daily.** JitoSOL: Jito's own pool value (TVL / supply). The other 12: Kamino's oracle
  price of the LST divided by its oracle price of JitoSOL, times Jito's value (round 8's method, reliable from Jan
  2024). INF: Kamino's GM-Sanctum market (INF / SOL oracle). Yield = growth of that value, so each pool's own fee is
  already taken out.
- **Checks (two sources per LST).** Against each pool's on-chain state now: every series within 1.4 bps (the value
  moved that much between 00:00 and the reading). Against DefiLlama's reported APY over the same days (Feb 2025 or
  Feb 2026 on): within 0.06 points a year for 12 of 13; bnSOL 0.16 points. Sanctum's public value API is **~6 months
  stale** (all values 2.8-4.0% below the pools' own), so it was not used. No bad daily prints needed fixing.
- **Native staking, per epoch (~2.1 days), for each of the 50 largest validators on Dec 1 2024:** the inflation
  reward from each vote account's commission payment (exact for validators with commission above 0; for 0%
  validators, the same epoch's reward rate times their vote credits: the rate agrees across validators to 1 part in
  100 million), plus Jito MEV tips paid to stakers (Jito's API; agrees with Jito's on-chain record to 0.03%), less the
  MEV commission and Jito's 3% TipRouter fee from Jan 30 2025. None of the 50 shared priority fees or block revenue
  with stakers. Checked against real stake accounts' exact rewards (check_native.json; see Limits).
- **Costs.** Switching between big LSTs: 10 bps a switch (13 bps out of bnSOL), from a live Jupiter sample (most
  pairs 0-7 bps at 10 SOL; selling bnSOL ~50 bps, so the slow unstake route is used for it). Moving native stake:
  one epoch (~2 days) without rewards plus 0.0002 SOL. Sensitivity: +15 bps a switch.
- **Tests.** Fit Jan - Nov 2024, score Dec 1 2024 - Nov 30 2026 (two years, read once). Bar: more SOL than holding
  JitoSOL, P < 0.01 (block bootstrap of weekly excess returns, 0.05 / 5 tests), and at most 5% of random-pick paths
  as good (the uncentred position).

## Results

### Each route's yield by year (SOL per SOL, after the pool's fee)

| LST | Jan-Nov 2024 | Dec 2024 - Nov 2025 | Dec 2025 - Nov 2026 | 2 years, a year | 10 SOL became |
|---|---|---|---|---|---|
| pSOL | - | - | 6.05% (+0.60) | - | - |
| INF | - | - | 6.05% (+0.60) | - | - |
| **jupSOL** | - | **8.94% (+0.89)** | **5.86% (+0.58)** | **7.39%** | **11.53 SOL** |
| dSOL | - | - | 5.84% (+0.58) | - | - |
| mSOL | 7.73% (+0.71) | 8.37% (+0.84) | 5.77% (+0.58) | 7.07% | 11.46 SOL |
| hSOL | - | 8.14% (+0.81) | 5.69% (+0.57) | 6.91% | 11.43 SOL |
| dfdvSOL | - | - | 5.69% (+0.57) | - | - |
| bbSOL | - | 7.65% (+0.76) | 5.43% (+0.54) | 6.54% | 11.35 SOL |
| **JitoSOL** | 7.91% (+0.72) | **7.67% (+0.77)** | **5.42% (+0.54)** | **6.54%** | **11.35 SOL** |
| JSOL | - | - | 5.32% (+0.53) | - | - |
| bSOL | 7.21% (+0.66) | 7.54% (+0.75) | 5.29% (+0.53) | 6.41% | 11.32 SOL |
| vSOL | - | 7.23% (+0.72) | 5.26% (+0.52) | 6.24% | 11.29 SOL |
| **bnSOL** | - | 6.74% (+0.67) | 5.18% (+0.52) | 5.96% | 11.23 SOL |
| Native, best public validator (Haus, 0% fees) | - | 8.40% | 5.79% | 7.11% | 11.47 SOL |
| Native, median public validator | - | 7.68% | 5.40% | 6.5% | 11.34 SOL |
| Native, worst public validator | - | 0.69% | 0.00% | - | 10.07 SOL |
| Plain SOL (not staked) | 0% | 0% | 0% | 0% | 10.00 SOL |

"-" = no value history for the whole year (the LST is newer, or Kamino listed it later). Figures in brackets: extra
SOL on 10 SOL that year. Native figures include one epoch lost when first delegating.

- **Spread between the best and worst big LSTs** (the big 4 by size: JitoSOL, mSOL, bnSOL, jupSOL): 2.2 points in
  year 1 (8.94% vs 6.74%), 0.7 points in year 2 (5.86% vs 5.18%). Across all 13 in year 2: 0.9 points.
- **Why they differ:** mostly the pool's fee (bnSOL takes 10% of rewards, JitoSOL 4%, jupSOL 5% from the pools'
  accounts now) and how much MEV and other income each pool passes on. jupSOL even beat native staking with Jupiter's
  own validator (11.53 vs 11.44 SOL), so it must receive extra income beyond plain staking (not checked here).
- **Yields fell everywhere** (Solana's inflation schedule and lower MEV): JitoSOL 7.9% in 2024, 5.4% in the last
  year, 4.8% over the last 90 days.

### Native staking with the 50 largest validators (Dec 1 2024)

| Year | best | median (public) | worst (public) | median (all 50) | stake-weighted 50 | JitoSOL |
|---|---|---|---|---|---|---|
| Dec 2024-Nov 2025 | 10.17% | 7.68% | 0.69% | 6.64% | 5.19% | 7.67% |
| Dec 2025-Nov 2026 | 5.79% | 5.40% | 0.00% | 5.18% | 3.62% | 5.41% |

- **21 of the 50 biggest validators charged 100% commission** (private nodes, such as exchanges' own): an outside
  staker earns nothing there. Of the 29 public ones, **12 beat JitoSOL** over the two years.
- The "best" 10.17% in year 1 is 86dGbSrK's one-off windfall (see test 4 below); without it the best public
  validator in year 1 was Haus at 8.40%.
- The best public ones: Haus 11.47, Helius 11.44, Jupiter 11.44, Jito2 11.40, binance staking 11.40 SOL.
- **The trap:** 2 public validators (6jzDwKeR..., BkSS8kGU...) **raised their commission to 100% on Dec 28 2024**;
  2 more (86dGbSrK..., 3Ty8DYNB...) lost their stake and stopped paying in 2025-2026; one (8Pep3GmY...) flipped
  between 0% and 100% several times. A staker who didn't check would have earned nothing for months.

### The five frozen tests (score period Dec 1 2024 - Nov 30 2026, 10 SOL)

| Test | switches | 10 SOL became | vs holding JitoSOL | year 1 / year 2 | P (bootstrap) | random paths as good | passes? |
|---|---|---|---|---|---|---|---|
| 1 rotate the big 4 by 30-day yield | 1 | 11.519 | **+0.170 SOL** | +0.116 / +0.044 | 0.0001 | 0.3% | **yes** |
| 2 rotate by 90-day yield | 1 | 11.519 | **+0.170 SOL** | +0.116 / +0.044 | 0.0001 | 0.25% | **yes** |
| 3 rotate when the gap beats the cost by 10 bps (W = 90, fitted) | 1 | 11.519 | **+0.170 SOL** | +0.116 / +0.044 | 0.0001 | 0.6% | **yes** |
| 4 native: top-yield validator of the 50, checked every 14 epochs | 7 | 11.369 | +0.019 SOL | +0.004 / +0.015 | 0.25 | 9.8% | no |
| 5 equal thirds in the top 3 (JitoSOL, mSOL, jupSOL), no switching | 0 | 11.439 | +0.090 SOL | +0.066 / +0.026 | 0.0001 | (baseline) | no (cannot) |
| Holding JitoSOL (the bar) | 0 | 11.349 | 0 | | | | |

- **Tests 1-3 are one and the same trade:** on Dec 2 2024 jupSOL led JitoSOL on both the 30- and 90-day yield, the
  rule switched once (10 bps) and jupSOL stayed ahead for two years. With 25 bps a switch it is still +0.153 SOL.
  Random paths with one switch at a random time to a random other big LST: median 11.36 SOL, 95th percentile
  11.45-11.48; the rule's 11.52 beat 99.4-99.8% of them.
- **Why the pass is weaker than "P = 0.0001" sounds:** it was one decision. Picking one of the four big LSTs at random
  on day one would have done as well 1 time in 4 (jupSOL was the best of the four). What makes it more than luck is
  that the ranking is very stable (persistence.json, after the verdict): across the big 4, the last 90 days' yield
  ranking matched the next 90 days' with a rank correlation of **0.95**, and the 90-day leader then earned at least
  as much as JitoSOL in **100% of 92 weeks** (30-day: 0.93 and 99%). Over all 13 LSTs: 0.91 and 100%.
- **Test 4** switched 7 times in two years, and the one-epoch delay of each move ate most of what it gained. On Apr 20
  2025 it moved into 86dGbSrK..., whose recent yield looked like 10% a year only because of a one-off windfall: its
  stake had just left, but it still produced blocks for an epoch, so that epoch's MEV tips (5.2 SOL) went to the
  ~80 SOL still delegated (+5.8% in two days, real for them, not repeatable). The rule moved on four weeks later; that
  validator stopped voting two weeks after that.
- **Test 5** (the safety baseline) took the three LSTs with 90 days of history on Dec 1 2024 (bnSOL had 16 days), so it
  was simply JitoSOL + mSOL + jupSOL in thirds: +0.09 SOL. The four possible "3 of the big 4" splits ended 11.34-11.44.

### Today (Nov 30 2026, after the verdict, for information)

Trailing 90-day yields: INF 5.42%, jupSOL 5.19%, pSOL 5.14%, mSOL 5.08%, hSOL 5.02%, dSOL 4.92%, JitoSOL 4.80%,
bnSOL 4.64%. Among the big 4 the rule still holds jupSOL: **0.39 points a year over JitoSOL, +0.04 SOL a year on
10 SOL**.

## Compared with other things the owner could do (Dec 1 2024 - Nov 30 2026)

| What | 10 SOL became (in SOL) | In dollars (SOL $237.60 then, $71.39 now) | Risk |
|---|---|---|---|
| Hold plain SOL | 10.00 SOL | $2,376 to $714 (-70%) | SOL's price only |
| **Hold JitoSOL** | **11.35 SOL (+13.5%)** | $2,376 to $810 (-66%) | + the pool's contract |
| Hold jupSOL (the rule) | 11.52 SOL (+15.2%) | $822 | + the pool's contract, one main validator |
| Native, best public validator | 11.47 SOL | $819 | the validator raising fees or stopping |
| BTC instead of SOL | 20.7 SOL's worth (+107% in SOL) | $2,376 to $1,479 (-38%) | BTC's price |
| The memecoin bot's rule | about -5% a trade | | |

Staking choices move the result by tenths of a SOL. The coin you hold moves it by half its value.

## What it would take in practice (10-20 SOL)

- **Holding one LST (what the owner already does):** one swap on Jupiter (~0.1%) in any Solana wallet; ~10 minutes
  once. Switching JitoSOL to jupSOL costs ~0.1% (about 0.01 SOL on 10 SOL) and has paid that back in ~1-3 months at
  the gap seen so far. Extra: 0.04-0.12 SOL a year on 10 SOL, 0.08-0.24 on 20 SOL.
- **Rotating:** check the four big LSTs' 90-day yields once a month (the pools' sites or Sanctum show them) and switch
  only if the leader's lead over the last 90 days is worth more than the swap (~0.4 points a year at 0.1% a swap).
  In two years this would have meant exactly one switch.
- **Native staking:** create a stake account in a wallet and delegate to a public validator with 0% commission;
  unstaking takes ~2-3 days. Check every month that the commission is still low and the validator still votes. The
  best public validators paid about as much as the best LST, the median as much as JitoSOL.
- Each swap may count as a sale for tax in some countries (no country assumed here).

## Risks of each route

| Route | Smart contract | Price below value (depeg) | Validator risk | Getting SOL back |
|---|---|---|---|---|
| JitoSOL | Solana's standard stake-pool program (audited, since 2022) | rare and small for the big 4 (round 8: 0.02-0.05% of hours 1% or more under) | spread over hundreds of validators | swap at once (~0.05-0.1%) or unstake (0.1%, ~2-3 days) |
| jupSOL | Sanctum's fork of the stake-pool program | same; DEX market a bit thinner | concentrated in Jupiter's validator | the same |
| mSOL | Marinade's own program | it dipped 15% for a moment in Dec 2023 (round 6) | spread | swap, or Marinade's unstake (0.2%) |
| bnSOL | the stake-pool program, run by Binance | selling it costs ~0.5% now (thin market) | Binance chooses | unstake (0.1%, ~2-3 days) is cheaper than selling |
| INF | Sanctum Infinity holds many LSTs: a bug in any of them hits it | | many | swap |
| Native | none beyond Solana's own stake program | none (no token) | the validator can raise its fee to 100% or stop (4 of 29 public big ones did); Solana has no automatic slashing today, a future upgrade could add it | ~2-3 days, no instant exit without selling the stake account |

## Forward paper test (proposed only; nothing built)

Since tests 1-3 passed, the owner's standing rule asks for a forward paper test before any money moves:

- **What to record, every Monday 00:00 UTC for 26 weeks (Dec 2026 - May 2027):** the four big LSTs' values from
  their own on-chain state (exact, no noise), their 30- and 90-day yields, the rule's paper holding (10 SOL starting
  in JitoSOL, test 2's rule: switch when the 90-day lead is worth more than the switch cost), a live Jupiter quote for
  that switch at 10 SOL, and holding JitoSOL.
- **The bar (fixed before it starts):** after 26 weeks the rule's paper 10 SOL is ahead of the JitoSOL holder after
  the quoted switch costs, and in at least 80% of the weeks the 90-day leader's next-4-week yield is at least
  JitoSOL's; and no week where the held token's swap price is more than 0.5% under its value.
- **What it can show:** at today's gap (+0.39 points a year) the expected lead after 6 months is only ~0.2%
  (0.02 SOL on 10 SOL). Values are exact, so even that is measurable, but the money involved stays small.

## Honesty

- **Tests:** exactly the 5 in the plan (k = 5). One amendment changed a test: test 4's random picks were limited to
  public validators (amendment 4, 22:52), after a dry run of the code on the fit period showed that drawing the 21
  private (100% commission) validators makes the null too easy; this was before any native yield of the score
  period was looked at, and it made test 4 harder to pass, not easier. The other amendments: sampled epoch dates
  (22:15), a corrected start date for the native fit period (Mar 18 2024, not Nov 2023), and a note on the order of
  scoring (22:22).
- **What was seen when (UTC, Nov 30 2026):** 21:45 start; round 4's yields (JitoSOL lowest of four) read with the
  brief; 21:57-22:08 live swap sample; 22:08 plan; 22:09-22:10 LST data downloaded and built (mechanics only
  printed); 22:11 fit and freeze; 22:12 LST tests scored; 22:22 validators fixed; 22:22-22:51 reward data
  downloaded; 22:52 amendment 4 and native code committed; 22:53 test 4 scored. After the verdict: persistence.json
  (does the ranking persist), today's trailing yields, which validators raised fees or stopped, the stake-account
  check (its stake-account data downloaded 22:24-23:12, run after 22:53), the BTC/SOL comparison.
- **The fit period was thin:** 11 months, and bnSOL had no history in it, so the fitted margin (variant 3) barely
  mattered: every LST rule made the same single switch.
- The Kamino market search turned up one market listing memecoin lending reserves; only token names were seen, the
  file was deleted, nothing from it was used. Nothing about pump.fun or the owner's bot was opened.

## Limits

- **Two scored years, and yields are falling.** JitoSOL paid 7.9% in 2024 and 4.8% over the last 90 days; every
  figure in SOL a year will be lower from here.
- **Value histories are indirect** for 12 LSTs (Kamino's oracle ratio times Jito's value), but agree with the pools'
  own state now and with DefiLlama's APY over 9-21 months (within 0.06 points a year; bnSOL 0.16).
- **Swap costs for the past are assumed** from one evening's quotes (10 bps, 13 out of bnSOL); bnSOL's thin sell side
  may have been different before.
- **Native model:** exact for the 85% of validator-epochs with commission above 0; for 0% validators the epoch's reward
  rate times their vote credits (the rate agrees across validators to 1e-8). It divides by the stake Jito's
  validator-history account records for each epoch; a few one-epoch glitches in that record (e.g. Galaxy at epoch
  1078, stake shown 27% low) inflate a single epoch by up to ~0.01 points. MEV uses Jito's reported tips (two
  sources agree), Jito's 3% fee assumed from Jan 30 2025. **Exact check against real stake accounts**
  (check_native.json; 6 of the 50, the 1st, 10th, ... 50th by size; 3 of them are private and their stakers indeed
  got nothing): for Helius (0% commission, so the modelled path), Jito1 and Luganodes the model matched the stake
  accounts' actual rewards to better than 0.001% in each of the last 41 epochs, and within 0.002-0.08 points a year
  at older sampled epochs (there the exact figure is itself biased a little low by MEV tips sitting undelegated in
  the accounts). Only inflation rewards are checked this way; MEV relies on Jito's two records agreeing.
- **The 50 validators are the largest on Dec 1 2024**, not chosen by quality; the best public ones were a mix of
  0%-fee operators and LST operators' own validators.
- **jupSOL's extra income** (it beat its own validator's native yield) was not traced; if it comes from a promotion it
  could stop.
- No taxes, no country assumed.

## Sources (all public, keyless; User-Agent "research-script")

- Jito pool stats: https://kobe.mainnet.jito.network/api/v1/stake_pool_stats (POST); Jito validator MEV history:
  https://kobe.mainnet.jito.network/api/v1/validators/{vote}
- Kamino oracle histories: https://api.kamino.finance/kamino-market/{market}/reserves/{reserve}/metrics/history
- DefiLlama yields: https://yields.llama.fi/pools, https://yields.llama.fi/chart/{pool}; sizes:
  https://api.llama.fi/protocol/{slug}
- Sanctum value API (found stale): https://extra-api.sanctum.so/v1/sol-value/current
- Solana public RPC: https://api.mainnet-beta.solana.com (getInflationReward, getAccountInfo, getMultipleAccounts,
  getProgramAccounts, getBlocksWithLimit, getBlockTime); Jito's validator-history program
  HistoryJTGbKQD2mRgLZ3XhqHnN811Qpez8X9kCcGHoa
- Jupiter quotes: https://lite-api.jup.ag/swap/v1/quote
- Binance daily closes: https://data-api.binance.vision/api/v3/klines
- Validator names: https://api.stakewiz.com/validators
- TipRouter fee and launch date: https://www.jito.network/blog/what-is-jito-tiprouter/ and
  https://www.jito.network/blog/jito-january-month-in-review/

## Files and rerun

All scripts: `/home/user/ClaudeBot/.venv/bin/python -I research/quant/round8/stakeroute/<script>`; RAW = a scratch
folder (raw downloads are not committed).

| File | What |
|---|---|
| PLAN.md | the plan, with the amendments table |
| probe.py, live.py, live_costs.json, size.json | source probes, the live swap-cost sample, LST sizes on Dec 1 2024 |
| common.py, fetch.py | shared helpers; downloads (`fetch.py --raw RAW --only jito kamino llama now binance vh times credits rewards mev exact`) |
| build_lst.py, lst_daily.csv | daily LST values, SOL per token at 00:00 UTC (`--raw RAW --out RAW/built`) |
| fit.py, fit_results.json, frozen.json | frozen choices on the fit period |
| sim.py, score_lst.py, score_lst.json | LST tests 1, 2, 3, 5 and the per-LST tables |
| select50.py | the 50 validators (`--raw RAW`) |
| build_native.py, native_epochs.csv, score_native.py, score_native.json | the 50 validators' staker yield per epoch; test 4 |
| check_native.py, check_native.json | the native model against real stake accounts' rewards |
| persistence.py, persistence.json | after the verdict: does the yield ranking persist |
| report.py, tables.md, validator_names.json | the tables above |

Order: fetch, build_lst, fit, score_lst, select50, fetch (rewards etc.), build_native, score_native, check_native,
persistence, report. The scoring scripts read RAW/built (lst_daily.csv, native.npz); the two CSVs here are copies of
what they read.
