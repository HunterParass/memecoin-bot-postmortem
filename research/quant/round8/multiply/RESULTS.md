# Results: does a leveraged staking loop on Kamino ("Multiply") earn more SOL than plain JitoSOL? (round 8)

## The answer

1. **No. Looping JitoSOL earned less SOL than just holding it.** Over the last two years (Dec 2024 - Nov 2026),
   10 SOL in plain JitoSOL became **11.35 SOL**. Looped at 2x it became **11.19**, at 3x **11.03**, at 5x **10.72**.
   More leverage meant a bigger loss.
2. **Why: borrowing SOL cost as much as staking paid, then more.** Year 1: staking paid 7.7% a year and borrowing SOL
   cost 7.7% (a wash). Year 2: staking 5.4%, borrowing 6.7%, so the loop paid to stay open. In year 2, borrowing cost
   more than staking paid in **3 weeks out of 4**. (In 2024 it was the other way round: +1.3 points, and 3x made
   +0.19 SOL in 11 months. That year did not repeat.)
3. **The "only loop while it pays" rule lost too: 10.98 SOL.** It went in and out 9 times. Each round trip cost
   about 0.04 SOL in swaps, and that ate everything. jupSOL looped 3x ended **+0.22 SOL** ahead of JitoSOL, but that
   is mostly jupSOL paying more on its own (plain jupSOL: 11.52), and it could easily be luck (1 chance in 7; the bar
   was 1 in 100). **0 of 5 tests passed.**
4. **No liquidation, and a price "depeg" can't cause one today.** Kamino values JitoSOL, mSOL and jupSOL by what
   their pools hold, not by their market price. The real danger is the borrow rate. At its worst the 5x loop owed
   **81%** of its collateral. Kamino liquidates at **92%**. A 30% borrow rate (about today's maximum) would liquidate
   a 5x loop in about 8 months.
5. **Real positions confirm the maths.** The 30 largest real JitoSOL loops on Kamino paid **7.17%** a year on their
   SOL debt over these two years. This study's model said **7.19%**.

**What it means for the owner.** Keep plain JitoSOL (or jupSOL, which paid a bit more: round 8's stakeroute). A loop
is a bet that staking pays more than borrowing SOL. For the last two years it didn't, and it still doesn't: over the
last 3 months, staking paid about 4.8% and borrowing SOL cost about 6%.

**Next action for you: none.**

## How it was done

- **Plan first.** PLAN.md was committed at 00:25 UTC on Dec 1 2026 (b3c1f24), before any borrow-rate history was
  downloaded. Three amendments are in its table, all made before the score period's rates were read (two sources
  swapped, the debt index, the fit start). The switch rule's settings were chosen on Jan - Nov 2024 only and frozen
  (31eae7f, 00:33:53). The five tests were then scored once (c7e21e2, 00:34:29).
- **The loop, day by day, in SOL.** Start: 10 SOL worth of JitoSOL. Open (what Multiply does in one transaction):
  borrow (L - 1) x 10 SOL by flash loan, swap it into the LST, deposit it all, borrow the SOL for real. Each day the
  collateral grows with the LST's pool value (staking), the debt grows with Kamino's SOL borrow cost, and the
  position is checked for liquidation (debt above 92% of the collateral's value, by the pool value and by Kamino's
  own recorded price, whichever is worse; a liquidation would have cost a 5% penalty on the whole debt). No
  rebalancing (Multiply doesn't). Close at the end: sell enough LST to repay the debt. The rest is marked at pool
  value, like the JitoSOL holder.
- **Costs (fixed in the plan from a live sample of Jupiter quotes at 10-100 SOL):** buying the LST 5 bps (the live
  price was actually 7-9 bps *better* than the value), selling it 12 bps (live: 8-10.5 bps), JitoSOL to jupSOL 10 bps,
  flash loan 0.001%, 0.001 SOL of network fees per open or close. Kamino charged no borrow fee.
- **The borrow cost.** Kamino's public history stopped carrying its borrow index in Jun 2024. On the 234 days it
  does carry it, the advertised borrow APY under-counted a real debt's growth by 0.5-1.4 points a year. So the debt
  grows by what lenders really received (the deposit exchange rate), grossed up by the share lent out and Kamino's
  cut. That matched Kamino's own index to 0.03% over those 234 days, and **matched the real debts of the 30 largest
  JitoSOL loops to 0.02 points a year over Nov 2024 - Nov 2026** (checked after the verdict).
- **The five frozen tests (k = 5), main market, Dec 1 2024 - Nov 30 2026:** (1) JitoSOL always-on 2x; (2) 3x;
  (3) the switch rule at 3x: every Monday, stay levered only if the last 28 days' staking yield beat the last 28
  days' borrow cost by more than X = 0 (W and X chosen on 2024 from 7 or 28 days x 0, 1, 2 or 4 points); (4) jupSOL
  always-on 3x; (5) JitoSOL always-on 5x. The brief's fifth idea (Kamino's own Multiply share price) does not exist:
  each Multiply position is a separate account, not a pooled vault, so 5x took its place (said in the plan).
- **The bar:** more SOL than plain JitoSOL, P < 0.01 (block bootstrap of weekly excess returns, 0.05 / 5), and for
  the switch rule, beat 95% of 2,000 random on/off timings with the same weeks levered.

## Results

### The five tests (10 SOL, Dec 1 2024 - Nov 30 2026)

| Test | 10 SOL became | vs plain JitoSOL | year 1 / year 2 | P | bootstrap paths at or below JitoSOL (uncentred) | highest debt / collateral | liquidations | passes? |
|---|---|---|---|---|---|---|---|---|
| Plain JitoSOL (the bar) | **11.349** | 0 | | | | | | |
| 1 JitoSOL 2x | 11.191 | **-0.159** | -0.008 / -0.151 | 0.99 | 99.2% | 50.6% | 0 | no |
| 2 JitoSOL 3x | 11.034 | **-0.316** | -0.015 / -0.301 | 0.99 | 99.2% | 67.5% | 0 | no |
| 3 switch rule 3x (28 days, X = 0) | 10.983 | **-0.366** | -0.217 / -0.149 | 0.996 | 99.9% | 66.7% | 0 | no |
| 4 jupSOL 3x | 11.567 | **+0.217** | +0.355 / -0.138 | 0.14 | 13.9% | 66.7% | 0 | no |
| 5 JitoSOL 5x | 10.720 | **-0.629** | -0.029 / -0.601 | 0.99 | 99.2% | 81.0% | 0 | no |

- **Year 1 was a wash, year 2 a loss.** The always-on loops were within 0.03 SOL of JitoSOL after year 1 (most of
  that the swap costs), then lost 0.15 / 0.30 / 0.60 SOL in year 2 at 2x / 3x / 5x.
- **The switch rule** was levered 31 of 104 Mondays in 9 separate stretches (Dec 2024, Jan-Feb 2025, Mar-Jun 2025,
  Jul 2025, Dec 2025 - Feb 2026, Apr 2026). Its timing was better than chance: it beat 93% of random timings with
  the same weeks levered (median random path 10.91 SOL); only 6.95% did as well. But each open-and-close cost about
  0.04 SOL, and with no costs at all it would have ended exactly level with JitoSOL (-0.0002 SOL). It failed every
  part of the bar.
- **jupSOL 3x** beat JitoSOL by 0.22 SOL, but plain jupSOL (after a 10 bps switch) already ended at 11.52 SOL, so
  the loop itself added only +0.05 SOL over holding jupSOL. In year 2 it lost 0.14 SOL against JitoSOL.
- **Uncentred:** if the same weeks came in a random order (block bootstrap, not re-centred), the JitoSOL loops ended
  at or below plain JitoSOL in 99% of paths; the jupSOL loop in 14%.

### The spread: staking yield minus the SOL borrow cost (Kamino main market)

| Period | JitoSOL staking | SOL borrow cost | spread | weeks negative | months negative | worst week | SOL lent out (avg) |
|---|---|---|---|---|---|---|---|
| Jan - Nov 2024 (fit) | 7.86% | 6.59% | **+1.28** | 13% | 1 of 11 | Mar 4 2024: borrow 9.6%, spread -2.1 | 79% |
| Dec 2024 - Nov 2025 (year 1) | 7.66% | 7.69% | **-0.03** | 56% | 8 of 12 | Feb 17 2025: borrow 11.1%, spread -3.7 | 85% |
| Dec 2025 - Nov 2026 (year 2) | 5.42% | 6.69% | **-1.26** | 73% | 11 of 12 | Jul 6 2026: borrow 16.4%, spread -10.2 | 89% |

- **Staking fell, borrowing didn't.** JitoSOL's yield fell from ~7.5-10% (late 2024 - early 2025) to 4.8% by
  Sep - Nov 2026. The SOL borrow cost stayed between 5% and 10% a year (monthly averages), because the pool stayed
  mostly 80-91% lent out. (The 30 largest real JitoSOL loops ran at a median 3.9x, 2.8-5.0x for most.)
- **The last 3 months (Sep - Nov 2026):** JitoSOL 4.8%, jupSOL 5.2%, mSOL 5.1%; SOL borrow 6.0%: still negative.
- **Spikes:** the worst single days' advertised borrow APY: 16% (2024), 19% (year 1), 27% (Jul 2026, in a week
  when 94% of the SOL was lent out). The rate curve caps the borrow rate when the pool is 100% lent out: at 150% a year (Oct 2023 - May
  2024), 80% (to Aug 2025), 30% (to Aug 2026), 36% now (checks.json, "curves").
- Monthly table (staking for all three LSTs, borrow, spread, utilisation): posthoc.json, "spread".

### Other LSTs, markets and leverages (descriptive, after the verdict; Dec 2024 - Nov 2026 unless said)

| Loop | 2x | 3x | 5x | vs plain holding of the same LST at 3x |
|---|---|---|---|---|
| JitoSOL, main market (tests 1, 2, 5) | -0.159 | -0.316 | -0.629 | -0.316 |
| JitoSOL, Kamino's Jito market (its own SOL pool) | -0.130 | -0.259 | -0.516 | -0.259 |
| mSOL, main market | +0.053 | +0.008 | -0.083 | -0.093 (plain mSOL 11.45) |
| jupSOL, main market | +0.192 | +0.217 | +0.266 | +0.047 (plain jupSOL 11.52) |
| mSOL, Kamino's Marinade market (May 2025 - Nov 2026 only) | -0.022 | -0.096 | -0.245 | -0.150 |
| JitoSOL, main market, Jan 2024 - Nov 2026 (3 years) | -0.033 | -0.064 | -0.126 | |

Figures are extra SOL on 10 SOL against plain JitoSOL, unless the last column. Over three years the 2024 gains
were all given back. Every loop of mSOL lost against simply holding mSOL; jupSOL's loop added a little over holding
jupSOL (+0.02 to +0.10 SOL), because jupSOL's yield stayed above the borrow cost longer.

### Sensitivity (extra SOL vs plain JitoSOL; decides nothing)

| | 2x | 3x | switch rule | jupSOL 3x | 5x |
|---|---|---|---|---|---|
| As scored | -0.159 | -0.316 | -0.366 | +0.217 | -0.629 |
| Every swap leg +20 bps | -0.205 | -0.407 | -1.137 | +0.102 | -0.812 |
| Kamino's advertised borrow APY instead of the real cost | -0.143 | -0.284 | -0.261 | +0.248 | -0.567 |
| No swap or network costs at all | -0.137 | -0.274 | -0.000 | +0.270 | -0.548 |

Even with free swaps, every JitoSOL loop lost: the spread itself was negative.

### Liquidation, oracle and stress

- **Kamino's oracle (read from the chain, Dec 1 2026):** each LST is priced as (its pool's SOL per token, read from
  the stake pool account itself: Jito's pool, jupSOL's pool, Marinade's state) x (SOL's dollar price), and SOL debt
  by the same SOL price. In a loop the SOL price cancels, so **the loan-to-value only moves with the pool value and
  the interest**. A market depeg (the LST trading below its value on DEXes) cannot liquidate anyone. A real loss
  inside the pool (a hack or slashing) would. Kamino's docs say the same, and say no SOL-LST Multiply position had
  been liquidated as of Mar 2026 (as indexed by a search engine; the page itself refuses scripted reads).
- **Was it always so?** Not quite. Kamino's recorded JitoSOL price sat within -79 / +65 bps of Jito's pool value in
  Dec 2023 - Jun 2024 (daily), and within -3 / +12 bps from Jul 2024 on. During the **Dec 12 2023 mSOL dip** (DEX
  price ~7.5% under value in the free hourly data, ~15% for a moment by round 6), Kamino's own mSOL price fell
  **1.1% against JitoSOL (1.7% against SOL)** in the 17:00 UTC hour and stayed 0.3-0.5% low for hours. So then it
  partly followed the market, smoothed. A 1.7% dip liquidates nothing below ~7x.
- **Closest calls (scored period):** debt reached 50.6% (2x), 67.5% (3x) and **81.0% (5x)** of the collateral, on
  Nov 27 2026, against 92% for liquidation. It drifts up while borrowing costs more than staking pays.
- **What a depeg would do with a market-price oracle (counterfactual):** a fall of **13%** would liquidate a 5x
  loop, **27.5%** a 3x, **46%** a 2x. A 15% flash depeg like mSOL's in Dec 2023 would have liquidated 5x, not 3x.
- **Being forced to close during a depeg** (for example to escape high borrow rates) is the other trap: you must sell
  the debt's worth of LST at the market price. At a 7.5% discount, closing a 3x loop on 10 SOL loses 1.5 SOL (20
  SOL of debt x 7.5%); a 5x loop, 3 SOL. With pool-value pricing you can usually wait instead.
- **A borrow-rate spike** (staking at 5%): at 30% a year (today's cap is 36%), a 5x loop is liquidated after ~240
  days and loses ~0.19 SOL a week on 10 SOL; 3x after ~550 days (0.10 SOL a week). At 100% (allowed by the 2023-25
  curves), 5x after ~80 days, 3x after ~180 days. The worst real week here was 16.4%.

### Checks (two sources each)

- **Borrow cost:** the lenders-based debt index against Kamino's own borrow index (Oct 2023 - Jun 2024): 0.03% apart
  over 234 days; against 30 real loops' debts (20,810 position-days without deposits, withdrawals or repayments,
  Nov 2024 - Nov 2026): 7.17% a year real, 7.19% model, quarter by quarter within 0.07 points (real_positions.json).
  Kamino's advertised APY ran 0.3-0.4 points under the real cost until early 2025 and matched it after.
  DefiLlama's copy of Kamino's lenders' rate agreed with borrow APY x share lent x (1 - Kamino's cut) to a median
  0.17 points a year.
- **LST values:** stakeroute's committed daily values (JitoSOL from Jito's own pool stats; mSOL and jupSOL from
  Kamino's oracle ratio x Jito's value, checked there against each pool's on-chain state and DefiLlama's APY).
  Kamino's recorded JitoSOL/SOL price matched Jito's value (above); inside the 30 real loops, Kamino valued the
  JitoSOL at a median +1.4 bps from Jito's pool value.
- **Risk settings:** decoded from the chain (onchain_config.json) and matching Kamino's own API (multiply-pairs).

## Compared with other things the owner could do (Dec 1 2024 - Nov 30 2026, 10 SOL)

| What | In SOL | In dollars (SOL $237.60 then, $71.39 now) | Risk |
|---|---|---|---|
| Hold plain SOL | 10.00 | $2,376 to $714 | SOL's price |
| **Hold JitoSOL** | **11.35** | $810 | + the stake pool's contract |
| Hold jupSOL | 11.52 | $822 | the same, one main validator |
| JitoSOL loop 3x (Kamino) | 11.03 | $788 | + Kamino, its oracle, liquidation, borrow spikes |
| JitoSOL loop 5x | 10.72 | $765 | the same, closer to liquidation |
| jupSOL loop 3x | 11.57 | $826 | the same as the JitoSOL loop |
| BTC instead of SOL | 20.7 SOL's worth | $1,479 | BTC's price |
| The memecoin bot's rule | about -5% a trade | | |

SOL's price moved the result by two-thirds; looping moved it by a few percent, mostly the wrong way. (SOL and BTC
figures: round 8 stakeroute, same dates.)

## What it would take in practice (10-20 SOL)

- **Doing it:** a Solana wallet; on Kamino's Multiply page, deposit JitoSOL and pick a leverage; one transaction
  opens it (flash loan, swap, deposit, borrow), one closes it. Cost at 3x on 10 SOL: ~0.01 SOL to open (20 SOL
  swapped in), ~0.025 SOL to close (20 SOL sold), plus network fees and a small refundable account deposit. Double
  for 20 SOL.
- **Watching it:** check weekly that the staking yield is above the SOL borrow rate (Kamino shows both) and how close
  the position is to its liquidation line. A spike can last weeks; closing needs SOL liquidity in Kamino's pool (when
  it is 100% lent out, a flash loan to close can fail until someone repays).
- **What it pays when it works:** at 3x, twice the spread on your stake. In 2024 (+1.3 points) that was ~+0.25 SOL a
  year on 10 SOL. In the last two years it was -0.0 and -0.25 SOL a year. Today it is negative.
- Each swap may be a taxable sale in some countries (no country assumed).

## Risks in plain words

- **Smart contracts:** a loop stacks Kamino's lending program, its Scope oracle, the LST's stake pool, Jupiter's
  router and flash loans. A bug in any one can lose the deposit (the Drift hack of Apr 1 2026 took ~$285M on Solana;
  round 8 lendrotate).
- **Oracle:** pool-value pricing protects against market depegs, not against a real loss in the pool; at 5x a real
  loss of 13% of the pool liquidates you (and costs 5x the loss in equity before that).
- **Liquidation:** comes from borrow cost above staking for long enough; the higher the leverage, the sooner.
- **Kamino itself:** it can change the limits (lower the 92% line), the
  rate curve (the cap was 150% in 2023-24) and which oracle it uses; only today's settings are known here. (Its
  program can phase in a lower line gradually, "auto-deleverage", which shrinks positions.)
- **Crowding:** loopers borrow the SOL that sets the borrow rate. When looping is popular, the pool is fully lent
  and the spread shrinks or turns negative, which is what happened in 2025-26.

## Honesty

- **Tests:** exactly the 5 in the plan (k = 5). The brief's fifth (Kamino's own Multiply share price) was replaced by
  5x before any data was read, because no such share price exists.
- **Not blind on levels:** earlier rounds had reported JitoSOL's yearly staking yield and Kamino's SOL *lending*
  rate, so a thin spread was expected (said in the plan). That is why the switch rule also had to beat random timing.
- **Amendments (all before the score period's rates were read):** (1) DefiLlama's borrow chart now needs payment
  (HTTP 402), so its lenders' chart was used for the cross-check; Kamino's borrow-and-staking endpoint turned out to
  report the LST's own borrow rate, so only its staking APY was kept. (2) The debt index: Kamino's history lacks its
  borrow index after Jun 2024; the advertised APY under-counted on the days that have it, so the lenders-based index
  was used (chosen on Oct 2023 - Jun 2024 rows only). This made the loops look *worse* than the advertised APY would
  have (by 0.02-0.06 SOL on the always-on loops, 0.10 on the switch rule), and the real positions later confirmed
  it. (3) The fit period
  starts Jan 1 2024 (the committed value file starts Dec 1 2023).
- **What was seen when (UTC, Dec 1 2026):** 00:05 start; 00:07-00:12 Kamino's endpoint list, its LST/SOL Multiply
  limits and the on-chain settings and oracle wiring; 00:15-00:22 live swap quotes; 00:25 plan committed;
  00:26-00:31 histories downloaded and built (counts, gaps and source differences only), the index gap found and the
  index method chosen on 2023-24 rows; 00:31 amendments committed; 00:33 fit and freeze; 00:34 the five tests scored
  once. After the verdict: the real-position check (00:35-00:40), the spread tables, the descriptive loops, the
  sensitivities and the stress cases, the Dec 2023 hourly prices.
- **Real positions:** found with one public getProgramAccounts call (5,794 main-market accounts with JitoSOL as first
  deposit; 1,577 JitoSOL-only against SOL debt), then the 30 largest Multiply ones' daily histories from Kamino's API.
  No address is written in the repository; only aggregates.
- Nothing about pump.fun, memecoins or the owner's bot was opened. Kamino's market list was filtered by name before
  printing (6 of 52 shown) and only LST/SOL Multiply pairs were kept, so no other token's name was read.
  GeckoTerminal was not used.

## Limits

- **Two scored years, one regime.** Loopers crowded Kamino's SOL pool in 2025-26. If staking yields rise or borrowing
  demand falls, the spread can turn positive again (it did in 2024), and a loop would then pay about (L - 1) x the
  spread. Nothing here says when.
- **Past liquidation settings are unknown.** Only today's 92% line (main market) is known; the highest debt ratio
  reached (81% at 5x) is reported so a different past line can be judged.
- **Daily data.** Kamino's daily rows are averages within the day; an intraday borrow spike is in them, an intraday
  price glitch may not be. The hourly check covers only the Dec 2023 week.
- **Swap costs for the past are assumed** from one evening's quotes (5 bps in, 12 bps out); the +20 bps sensitivity
  shows they don't change the verdict.
- **Rewards ignored:** Kamino points/KMNO and Jito points paid loopers in 2023-24; they are not counted (they would
  have helped the fit year most).
- The descriptive Jito- and Marinade-market loops use the same lenders-based method, not checked against real
  positions there.

## Sources (all public, keyless; User-Agent "research-script")

- Kamino API (endpoint list): https://api.kamino.finance/openapi/json?openapi=3.0.0 ; reserve history:
  https://api.kamino.finance/kamino-market/{market}/reserves/{reserve}/metrics/history ; staking APYs:
  https://api.kamino.finance/kamino-market/{market}/reserves/{reserve}/borrow-and-staking-apys/history ; Multiply
  limits: https://api.kamino.finance/markets/multiply-pairs ; markets: https://api.kamino.finance/v2/kamino-market ;
  real positions: https://api.kamino.finance/v2/kamino-market/{market}/obligations/{obligation}/metrics/history
- Solana public RPC (Kamino reserve and market accounts, Scope oracle accounts, stake pools, getProgramAccounts):
  https://api.mainnet-beta.solana.com ; Kamino lending program KLend2g3cP87fffoy8q1mQqGKjrxjC8boSyAYavgmjD
- Jupiter quotes: https://lite-api.jup.ag/swap/v1/quote
- DefiLlama yields (Kamino main-market SOL, lenders): https://yields.llama.fi/chart/525b2dab-ea6a-4cbc-a07f-84ce561d1f83
  (the lend/borrow chart https://yields.llama.fi/chartLendBorrow/... answered 402)
- LST values: research/quant/round8/stakeroute/lst_daily.csv (Jito: https://kobe.mainnet.jito.network/api/v1/stake_pool_stats)
- Kamino docs (blocked to scripts; content as indexed by a search engine, Dec 1 2026):
  https://kamino.com/docs/security/oracles/lst-oracles , https://kamino.com/docs/products/multiply/risks

## Files and rerun

| File | What |
|---|---|
| PLAN.md | the plan, with the amendments table |
| probe.py, probe_config.py, onchain.py, onchain_config.json, inspect_layout.py | endpoint probes; Kamino's markets and Multiply limits; the on-chain settings and oracle wiring |
| live.py, live_costs.json | the live swap-cost sample |
| common.py, fetch.py, build.py, checks.json | downloads; the daily table; data checks |
| inspect_index.py, index_check.json | the borrow-index check behind amendment 2 |
| sim.py, selftest.py | the loop's accounting, the switch rule, random timing, the bootstrap; checks on made-up data |
| fit.py, fit_results.json, frozen.json | the fit period and the frozen choices |
| score.py, score_results.json | the five tests |
| posthoc.py, posthoc.json, inspect_dec2023.py | after the verdict: spread tables, other loops, sensitivities, stress |
| real_positions.py, real_positions.json, inspect_real.py | after the verdict: real loops' debt growth against the model |

```
S=/path/to/scratch/r8multiply      # raw downloads, not committed
P=/home/user/ClaudeBot/.venv/bin/python
D=research/quant/round8/multiply
$P -I $D/onchain.py --raw $S/onchain --out $D/onchain_config.json
$P -I $D/live.py --raw $S/live --sweeps 3 --every 200 && $P -I $D/live.py --summarise $S/live --out $D/live_costs.json
$P -I $D/fetch.py --raw $S                                     # ~2 min, ~11 MB
$P -I $D/build.py --raw $S --out $S/built --checks $D/checks.json
$P -I $D/inspect_index.py --raw $S --out $D/index_check.json
$P -I $D/selftest.py
$P -I $D/fit.py --daily $S/built/daily.csv --out $D/fit_results.json --frozen $D/frozen.json
$P -I $D/score.py --daily $S/built/daily.csv --frozen $D/frozen.json --out $D/score_results.json
$P -I $D/posthoc.py --raw $S --frozen $D/frozen.json --out $D/posthoc.json
$P -I $D/real_positions.py --raw $S/real list && $P -I $D/real_positions.py --raw $S/real fetch --n 30
$P -I $D/real_positions.py --raw $S/real compare --daily $S/built/daily.csv --out $D/real_positions.json
```
