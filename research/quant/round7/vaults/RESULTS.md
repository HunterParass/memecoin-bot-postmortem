# Hyperliquid vaults (HLP and copy-trading vaults) vs lending USDC (round 7, Nov 30 2026)

## The answer

1. **Copy-trading vaults lost money for a beginner.** Each month I put money equally into the 5 vaults with the best
   APR, the way the app invites you to. Over the last 12 months that turned **$2,000 into $1,561 (-22%)**. Lending the
   same dollars on Kamino turned $2,000 into **$2,081**. Every other way of picking also lost (-4% to -31%), and so did
   picking at random (about -16%).
2. **Vaults blow up often.** About **1 in 4 of the APR picks lost more than 20% in a single month** (1 in 8 vaults
   picked at random). Of the 9,480 vaults ever made, **6,438 are now closed**. In the 22 months before (Feb 2024 - Nov
   2025), every one of the 54 ways of picking I tried lost money.
3. **HLP, the exchange's own vault, did better, but not provably.** It turned $2,000 into **$2,177 (+8.9%)** over the
   last 12 months, against $2,081 from lending. Most of that (+7%) came in one month. A gap that size could be luck
   (P = 0.25; the bar was 0.01). Its yearly pay has shrunk fast: **62% (2023), 46% (2024), 17% (2025), 9.5% (2026)**.
4. **HLP's risks are real.** Everything sits on one exchange and one bridge. Traders have dumped losses on it four times
   ($1M-$13M each). You must wait 4 days to get out.
5. **Nothing passed the bar.** For idle money the answer stays the same as round 4: stake SOL (~4.8% a year, in SOL)
   or lend USDC (~4-5% a year, in dollars).

**What it means for the owner.** Don't use copy-trading vaults: the ones that look best on the vault list are mostly
lucky gamblers, and many go to zero. HLP was the only Hyperliquid vault that earned more than lending. It paid
~$100 a year more on $2,000, mostly in one lucky month, with exchange risk on top. That isn't a reason to move money.

**Next action for you: none.**

V = computed here from raw history I downloaded and checked; C = a website's own claim; R = reported in the news.

## 1. How it was done

- **The data (V).**
  - Hyperliquid's public vault list (`stats-data.hyperliquid.xyz/Mainnet/vaults`) has all 9,480 vaults ever made,
    including the 6,438 closed ones.
  - For every one of them, I downloaded its full history (`vaultDetails`: account value and profit over time) from
    the public info API, with no failures.
  - Closed vaults keep their history, so a vault that blew up and closed is counted, not lost (survivorship).
- **A vault's return** comes from its account value and cumulative profit at its own history points: weekly for
  younger vaults, every two weeks for older ones. Deposits and withdrawals are taken out (Modified Dietz).
- **A month's hold** runs from a vault's first history point on or after the 1st of the month to its first point on
  or after the 1st of the next month. The picking signal uses only data up to the 1st, so there's no look-ahead.
- **Costs.**
  - The leader's 10% share of every monthly gain: you withdraw monthly, so you pay it monthly.
  - 0.05% a month (0.6% a year) for getting USDC onto Hyperliquid and back.
  - HLP takes no fee.
- **The rules tested.** "N" is how many vaults are bought each month; "TVL" is the money in a vault.

  | Rule | How it picks each month |
  |---|---|
  | **B**, "sort by APR" (fixed) | the top 5 by the last 30 days' return (the app's APR is a current number only; its ranking matches the 30-day return, rank correlation 0.98); vaults 30+ days old with $100k+ |
  | **P**, "the biggest" (fixed) | the 5 largest vaults 30+ days old |
  | **T30** (tuned) | top N by the last 30 days' return |
  | **T90** (tuned) | top N by the last 90 days' return |
  | **HLP** | deposit once and hold |

  T30 and T90 were tuned on Feb 2024 - Nov 2025: N of 3, 5 or 10, minimum age 30, 90 or 180 days, minimum TVL $10k,
  $100k or $1M. The best version of each was frozen and committed before the last 12 months were computed.
- **The bar** (k = 5, so P < 0.01).
  - **The test:** Dec 1 2025 - Nov 30 2026, scored once.
  - **What passing takes:** beating Kamino USDC lending month by month, and, for picking rules, beating a random pick
    of the same number of eligible vaults.
  - **The P value** comes from a block bootstrap over the 12 months (blocks of 3).

## 2. Results: the last 12 months (scored once)

| Strategy | A year | $2,000 becomes | Worst month | Worst drop | Losing months | Picks that lost >20% in a month | vs lending, P | vs random pick, P | Pass |
|---|---|---|---|---|---|---|---|---|---|
| **HLP** (hold) | **+8.9%** | **$2,177** | -0.6% | -0.6% | 4 of 12 | - | 0.25 | - | no |
| B: top 5 by APR, $100k+ | -22.0% | $1,561 | -25.6% | -44.8% | 7 of 12 | 15 of 60 (25%) | 0.54 | 0.42 | no |
| P: the 5 biggest | -4.3% | $1,914 | -42.0% | -42.0% | 5 of 12 | 6 of 60 (10%) | 0.44 | 0.17 | no |
| T30: top 10 by 30-day return, 180+ days, $100k+ | -22.3% | $1,555 | -14.4% | -37.3% | 8 of 12 | 22 of 120 (18%) | 0.72 | 0.50 | no |
| T90: top 10 by 90-day return, 180+ days, $1M+ | -30.5% | $1,389 | -35.3% | -44.5% | 5 of 12 | 15 of 103 (15%) | 0.79 | 0.97 | no |
| Random pick (expected), same vaults as each rule | -15% to -18% | $1,630-1,690 | | | | ~12% of picks | | | |
| **Kamino USDC lending** | **+4.0%** | **$2,081** | +0.1% | 0% | 0 of 12 | - | | | (bar) |
| JitoSOL held, in dollars | -44.0% | $1,121 | -29.9% | -44.0% | 8 of 12 | - | | | |

- **Random picks.** Of 10,000 simulated random portfolios, **74-91% lost money** over the year. B and T30 landed in the
  middle of them. P did better than 71% of them and T90 worse than 93%.
- **Closures.**
  - Vaults picked by B are now closed in 8 of its 60 pick-months; for T30 it's 17 of 120.
  - Of the 70 vaults that had $100k+ on Dec 1 2025, **24 are now closed**.
  - 2 of B's picks and 2 of T30's emptied out within the month they were held.
- **A bad month for everyone:** in Nov 2026, 21 of the 70 vaults with $100k+ lost more than 20%, and the median one lost
  4.8%.
- **Only vaults that still accept deposits today** (not scored): B -34.7%, P -2.8%, T30 -19.1%, T90 -26.4% a year.
  That's no better.
- **The return formula didn't matter here.** The plan's original formula gives exactly the same test-year numbers.
- Month-by-month figures and every pick, with its vault name, are in TABLES.md and test_picks.csv.

## 3. Results: the 22 earlier months (Feb 2024 - Nov 2025, used only to choose)

| Strategy | A year | $2,000 becomes | Worst month | Worst drop | Picks that lost >20% |
|---|---|---|---|---|---|
| HLP | +28.6% | $3,171 | -0.4% | -0.4% | - |
| B | -66.8% | $265 | -55.6% | -90.7% | 40 of 110 (36%) |
| P | -88.0% | $41 | -58.9% | -98.6% | 36 of 110 (33%) |
| Random pick, $100k+ | -63.5% | $315 | -46.6% | -90.0% | - |
| All 54 tuned versions | -37% to -90% | | | | 15-45% of picks |
| Kamino USDC lending | +8.1% | $2,308 | +0.3% | 0% | - |
| JitoSOL in dollars | +28.6% | $3,172 | -35.5% | -46.1% | - |

**A caution on these levels.** A few intervals have money going into and out of a vault between two history points,
and nobody can see how much was in the vault when it made its profit. How they are counted moves these numbers a lot:
- **The plan's original formula** gave B -4.3% a year and its random pick +14%.
- **The fixed formula** gives B -66.8%.

Under either one, no picking rule beat lending (8.1%) or HLP (28.6%). The test year is unaffected (section 2).

## 4. HLP since it opened (V)

HLP is the exchange's own vault. It makes markets, takes over positions when traders are liquidated, and supplies USDC
to Hyperliquid's lending ("Earn"), per the docs. Its history covers the whole of HLP: its account value equals the
list's $152.8M.

| | 2023 (Jun-Dec) | 2024 | 2025 | 2026 (to Nov 30) | All 42 months |
|---|---|---|---|---|---|
| HLP | +62.0% | +45.6% | +17.0% | +9.5% | +37.2% a year ($2,000 -> $6,047) |
| Kamino USDC lending | +2.2% (5% a year assumed to Oct 2023) | +10.8% | +4.9% | +3.7% | +6.2% a year |

- **Worst month:** -0.5% (Apr 2026). It lost money in only 4 of 42 months and beat lending in 31 of them.
- **Worst drop between its two-week history points:** -5.2% (Nov 29 - Dec 13, 2023). The worst fall from a peak was
  -5.9%. One-day hits inside a fortnight don't show at this resolution.
- **Lumpy pay.** In the last 12 months, +7.0% of its +8.9% came in the month starting Jan 2026. Most other months
  earned about 0-0.5%. October 2025 (+8.0%) held the Oct 10 crash, when HLP reportedly earned ~$40M. CoinGecko
  attributes ~41% of HLP's lifetime profit to that crash and one other event.
- **Size.** It grew from $1.6M (Jun 2023) to a peak of ~$584M (Nov 2025) and is $172M today.
- **Lock-up:** you can withdraw 4 days after your last deposit (docs). It takes no fee.

**Incidents (R):**

| Date | What happened | HLP's loss | Size of HLP then (V) |
|---|---|---|---|
| Mar 12, 2025 | An ETH whale on 50x withdrew margin and was liquidated; HLP closed the position at a loss | ~$4M | ~$500M (0.8%) |
| Mar 26, 2025 | JELLY: a trader pumped a thin memecoin so HLP inherited a losing short; validators delisted it at a chosen price | ~$12-13.5M at worst, closed at ~+$0.7M | ~$500M |
| Oct 10, 2025 | The biggest liquidation day in crypto; HLP took over liquidations | **gained** ~$40M | ~$500M |
| Nov 12-13, 2025 | POPCAT: a trader spent ~$3M to push the market; HLP absorbed the liquidations | ~$4.9M | ~$580M |
| Apr 2026 | Fartcoin: leveraged positions in a thin market liquidated onto HLP | ~$1.2-1.5M (-0.35% that day) | ~$430M |

None of these made a losing calendar month bigger than -0.5%. Each shows that HLP is where other traders' losses
land.

## 5. The comparison, in one place

| What | A year, last 12 months | On $2,000 | Worst month | What can go wrong |
|---|---|---|---|---|
| **Stake SOL (JitoSOL)** | **~4.8% in SOL** (round 4); -44% in dollars because SOL fell | +0.048 SOL per SOL | never lost SOL | the staking contract; SOL's price if you count in dollars |
| **Lend USDC (Kamino)** | **+4.0%** (+8.1% the 22 months before) | $2,081 | +0.1% | the lender's contract, bad debt, USDC's peg, slow withdrawals when fully lent |
| HLP | +8.9% (not proven better) | $2,177 | -0.6% | the exchange and its bridge, manipulation losses, 4-day lock, falling pay |
| Copy-trading vaults, picked by APR | -22% | $1,561 | -26% | everything above plus the leader: 1 in 4 picks lost 20%+ in a month |
| The memecoin bot's rule | ~-5% a trade (the brief's figure) | - | - | - |

## 6. Other vault products (context only)

- **Drift (Solana).** Drift's vaults and insurance fund had public histories before the Apr 1, 2026 hack; its API and
  data bucket are gone (round 4). Reports say the hack hit vault depositors' money and spared the insurance fund
  (R: [crypto.news](https://crypto.news/drift-says-insurance-fund-untouched-after-attack-withdrawals-to-resume/),
  [CoinDesk](https://www.coindesk.com/tech/2026/04/02/how-a-solana-feature-designed-for-convenience-let-an-attacker-drain-usd270-million-from-drift)).
  So no history could be checked.
- **Neutral Trade vaults (Solana, C).** DefiLlama has only 113 days of claims (Aug - Nov 2026) for 7 USDC strategy
  vaults. Their claimed yields swing between 0% and ~31% a year, and five of them claim 0% today. That's too short and
  too unsteady to judge. Some Drift-based vaults of this kind were reportedly frozen by the hack.
- **Hyperliquid's own USDC lending ("Earn", C).** DefiLlama shows 3.6% a year on average over the last 41 days, 2.6%
  today, which is below Kamino.
- **HLP on DefiLlama (C).** It claims 11.2% a year on average over the last 41 days. That agrees with the ~0.3-1.3% a
  month measured here for Oct-Nov.
- **A HyperEVM "vault" app** (HypervaultFi, built on Hyperliquid's EVM side, not a Hyperliquid vault) disappeared
  with ~$3.6M of deposits in Sep 2025 (R: CoinStats). Outside apps add their own risk.

## 7. Risks in plain words

- **The exchange itself.**
  - Hyperliquid is its own blockchain, run by a small set of validators.
  - USDC reaches it through Hyperliquid's bridge, which those validators control.
  - If the chain, the bridge or the validators fail or are hacked, everything on it is at risk at once: HLP, every
    vault, and any margin.
  - Drift's vault depositors lost their money in Drift's hack (Apr 2026).
- **The rules can change in a crisis.** With JELLY, the validators delisted the coin and chose its settlement price.
  That saved HLP's depositors, but it shows the exchange can step in. Next time it might not, or not in your favour.
- **HLP takes the losses nobody else wants.** It inherits liquidated positions, and traders have deliberately pushed
  thin markets to dump losses on it (section 4).
- **Lock-ups.** HLP lets you out only 4 days after your last deposit; user vaults, 1 day. In a panic, you wait.
- **The vault leader.**
  - A user vault is one trader with your money. They can lose it all in one liquidation, or close the vault at any
    time.
  - They take 10% of your gains and none of your losses, which pays them to take risk.
  - They must keep at least 5% of the vault themselves.
- **What the vault list shows you.**
  - It shows today's survivors with their recent returns, and two-thirds of all vaults are closed.
  - The best recent APR didn't predict next month: B did no better than a random pick.
- **The dollar itself.** Vaults hold USDC. USDC lost its peg once (to ~$0.88 in March 2023, when a bank holding its
  reserves failed).
- **Who may use it.** Hyperliquid's terms are reported to exclude US persons, residents of Ontario (Canada) and
  sanctioned countries (R, secondary sources:
  [Datawallet](https://www.datawallet.com/crypto/hyperliquid-supported-and-restricted-countries),
  [CoinPerps](https://www.coinperps.com/learn/hyperliquid-restricted-countries)). The app's own terms page couldn't be
  read without a browser. No country is assumed here: check your own before any money moves.
- **Taxes.** Each monthly switch is a withdrawal and a deposit, possibly a taxable event every month. Not modelled.

## 8. What it would take in practice (described, not done)

**HLP:**
1. Sell SOL for USDC.
2. Move the USDC onto Hyperliquid: through its bridge from Arbitrum, or the app's deposit flow.
3. Open the Vaults page and deposit into HLP.
4. To get out: withdraw at least 4 days after the deposit, bridge back ($1 Hyperliquid fee plus bridge costs), and buy
   SOL if wanted.

That's about an hour the first time, with a wallet and an exchange account on a new chain.

**A monthly vault-picking rule** adds a withdrawal and a new deposit every month, about 15 minutes each time.

No paper test is proposed, because nothing passed. If HLP were ever reconsidered, the bar would be: its last 12
months beating USDC lending by 5+ points a year, at P < 0.01, with no new incident.

## 9. Honesty: what was tried, and what was seen when

- **15:45-16:03 UTC, Nov 30 (before the data).** I read the docs and ran a metadata probe: counts, field names and the
  time grid only. Then I committed PLAN.md at 15:54 (8c8d2e7) and the scripts at 16:03 (ef11fa2), before any return
  was computed. The download ran 15:55-18:58.
- **Amendment 1 (19:02 UTC, before any return was read).**
  - The pre-registered accuracy check failed: interpolating to calendar dates erred by a median 1.13 points a month,
    against a limit of 1.0.
  - The formula itself erred by only 0.20 points between a vault's own history points.
  - So every return is now measured between a vault's own history points, with no interpolation (aefdd74).
- **Amendments 2 and 3 (19:04-19:08 UTC, after the training months were read, before any test month).** Training
  ran four times (19:03, 19:05, 19:07, 19:09). The first three runs found two problems:
  - A bug let the return index go negative when losses exceeded the starting value. Fixed with a -99.99% floor.
  - Some intervals had money going in and out between history points (one showed +9,045%). My first fix also shrank
    genuine gains, so I narrowed it. The final rule applies only when net withdrawals exceed 1.5x the starting value.

  The first three runs' choices were discarded; frozen.json comes from the fourth run, committed at 19:10:03
  (a7937a7). The first two runs had "winners" at +105% and +164% a year that were artefacts. The one scoring run
  started at 19:10:07. The plan's original formula is reported as a sensitivity.
- **Variants.**
  - 54 tuned versions (T30 and T90), plus B, P and HLP; k = 5 scored.
  - Not scored: the only-open-to-deposits sensitivity and the original-formula sensitivity.
  - score.py was run once.
- **Blinding.**
  - No bot data, journal, shadow file or pump.fun data was opened.
  - The HLP incident news names memecoin perps on Hyperliquid (JELLY, POPCAT, Fartcoin). Those are exchange events
    from 2025-2026, not the owner's BOOST-rule outcomes, so there's nothing for research/EXPOSURE_LOG.md.
  - The shared scratch folder holds other agents' files, which I left unopened.

## 10. Limits

- **Only 12 test months.** That's too few to prove a small edge either way: "not proven" is not "proven worse". For
  user vaults, though, the losses are large and consistent with the 22 earlier months.
- **Coarse history.** Weekly or two-weekly points miss one-day blow-ups inside an interval, and hide money that comes
  and goes between points (section 3). Holding months last 4-6 weeks on the two-week grid; the benchmarks use calendar
  months.
- **No exact depositor records.** The vault's per-share growth stands in for a depositor's return. The leader's 10% is
  charged on each month's gain.
- **"Accepts deposits" is today's flag only.** Some vaults picked in the past may not have taken new money then.
- **Not modelled.** Slippage when a withdrawal forces a vault to close positions (it's inside the vault's results),
  bridge failures, taxes, and the owner's time.
- **Different kinds of number.** Incident losses are news reports (R); the context yields are claims (C).

## 11. Sources

- **Hyperliquid docs (read Nov 30 2026).**
  - [Protocol vaults (HLP, 4-day lock)](https://hyperliquid.gitbook.io/hyperliquid-docs/hypercore/vaults/protocol-vaults)
  - [Vaults: 10% profit share; protocol vaults no fee](https://hyperliquid.gitbook.io/hyperliquid-docs/hypercore/vaults/hypercore-vaults-legacy)
  - [For vault leaders: 5% minimum, 10k USDC creation fee, closing](https://hyperliquid.gitbook.io/hyperliquid-docs/hypercore/vaults/for-vault-leaders-legacy)
  - [For depositors: 1-day lock for user vaults](https://hyperliquid.gitbook.io/hyperliquid-docs/hypercore/vaults/for-vault-depositors-legacy)
  - [Info endpoint, vaultDetails](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/info-endpoint)
  - [Rate limits](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/rate-limits-and-user-limits)
- **Data (V), keyless.**
  - `https://stats-data.hyperliquid.xyz/Mainnet/vaults`
  - `POST https://api.hyperliquid.xyz/info {"type":"vaultDetails"}`, all 9,480 vaults
  - Kamino `https://api.kamino.finance/kamino-market/7u3HeHxYDLhnCoErrtycNokbQYbWGzLs6JSDqGAv5PfF/reserves/D6q6wuQSrifJKZYpR1M8R4YawnLDtDsMmWM1NbBmgJ59/metrics/history`
    (from Oct 12 2023)
  - DefiLlama `https://coins.llama.fi/chart/solana:J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn`, `https://yields.llama.fi/pools`,
    `https://yields.llama.fi/chart/{pool}`
- **Incidents (R).**
  - ETH whale: [The Block](https://www.theblock.co/post/345866/hype-drop-hlp-vault-loss-hyperliquid-whale-liquidation)
  - JELLY: [The Block](https://www.theblock.co/post/348314/hyperliquid-delists-jellyjelly-memecoin-amid-whale-manipulation-fiasco),
    [FXStreet](https://fxstreet.com/cryptocurrencies/news/hyperliquid-escapes-liquidity-crisis-following-jellyjelly-short-squeeze-delists-token-202503262225),
    [CoinGecko HLP analysis](https://www.coingecko.com/learn/hyperliquid-hlp-vault-analysis)
  - Oct 10: [The Defiant](https://thedefiant.io/newsletter/defi-daily/the-ultimate-10-10-crash-autopsy)
  - POPCAT: [Cointelegraph](https://cointelegraph.com/news/hyperliquid-hlp-popcat-attack-3m-wipeout)
  - Fartcoin: [Phemex News](https://phemex.com/news/article/hyperliquid-hlp-incurs-12m-loss-from-fartcoin-position-manipulation-71932)
  - HypervaultFi: [CoinStats](https://coinstats.app/news/d71c33dd5db707038c77b07a72c4f16c2912ad344fbc2e006dda14c2b7f52fe3_HypervaultFi-accused-of-rug-pull-after-draining-36M)
- **Round 4's staking and lending results:** research/quant/round4/beyond/RESULTS.md.

## 12. Files and rerun

| File | What |
|---|---|
| PLAN.md | the plan (committed before any return) and the Amendments table |
| fetch.py, fetch_docs.py | download everything into a scratch folder (~2.8 hours, mostly the 9,480 vault histories at ~1 a second) |
| probe.py, probe_grid.py | the metadata-only probes run before the plan |
| common.py, rules.py | return math (with a self-test: `python -I common.py`) and the picking rules |
| checks.py, checks.json, diag_check3.py, diag_check3.json | data checks and amendment 1's diagnosis |
| diag_train.py, diag_amend3.py, inspect_*.py, verify_sens.py | training-period diagnostics behind amendments 2-3; result printers |
| train.py, train_results.json, frozen.json | the training months and the frozen choices |
| score.py, results.json, test_monthly.csv, test_picks.csv, hlp_monthly.csv | the one scoring run |
| context.py, context.json | DefiLlama claims for other vault products |
| report.py, TABLES.md | all tables |

```
RAW=<scratch>/r7vaults/raw
PY="nice -n 10 /home/user/ClaudeBot/.venv/bin/python -I"
$PY research/quant/round7/vaults/fetch.py --raw $RAW --what list kamino llama details
$PY research/quant/round7/vaults/checks.py --raw $RAW
$PY research/quant/round7/vaults/train.py --raw $RAW      # rewrites frozen.json: compare before scoring again
$PY research/quant/round7/vaults/score.py --raw $RAW
$PY research/quant/round7/vaults/report.py
```

The raw downloads were deleted after the run.
