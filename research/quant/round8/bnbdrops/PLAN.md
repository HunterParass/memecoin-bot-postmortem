# BNB plus its free airdrops: a better hold than BTC? The plan, fixed before any price was read (Nov 30, 2026)

**The question.** Binance gives BNB holders free tokens: Launchpool (stake BNB, farm a new token for a few days),
HODLer Airdrops (BNB in Simple Earn gets retroactive airdrops) and Megadrop (BNB in Locked Products). A holder who
sells every free token as soon as it trades adds that to BNB's own return. How big was this "airdrop yield" per BNB,
year by year? And was BNB plus its airdrops a better hold than BTC (or than SOL staked), on return and on risk?

Written after building the drops table (`drops.csv`, from Binance's announcements and its Launchpool page) and before
any price was downloaded or read. Later changes go in the Amendments table at the end, with the time and whether any
of their data had been read.

**What I knew before (on record).** General knowledge, not data read for this study: the rough price paths of BNB
(about $20-30 in 2020, $600 peaks in 2021, $200-300 in 2022-23, $500-700 in 2024, higher in late 2025), BTC and SOL up
to about mid-2026; that early Launchpools (2020-21) were widely said to pay a lot; and loose community talk that
HODLer Airdrops paid "double digits a year" in 2025. I have not seen any figure for 2026 and no price file was opened.

## Data (public, keyless, ~1 request a second, User-Agent "research-script")

| What | Source | Used for |
|---|---|---|
| Announcement lists | Binance CMS `bapi/composite/v1/public/cms/article/list/query`, catalogs 48 (New Cryptocurrency Listing), 49 (Latest Binance News), 93 (Latest Activities), 128 (Crypto Airdrop) | finding every drop announcement |
| Announcement text | Binance CMS `.../cms/article/detail/query?articleCode=` | token amounts, pools, periods, listing times |
| Launchpool page | Binance `bapi/earn/v1/friendly/launchpool/project/listV3` (completed projects) | per pool: reward, **total BNB staked**, farm start/end, trading time |
| Token prices | data.binance.vision spot klines: 1-minute for the first trading day (+ the next day), 1-day for the farm months | sale prices |
| BNB, BTC, SOL | data.binance.vision spot 1-day klines (BNBUSDT, BTCUSDT, SOLUSDT), Jan 2020 - Nov 29, 2026 | the holds |

USDT is taken as US$. A token is priced on its Binance spot USDT market; if that has no trade, the first of FDUSD,
USDC, BUSD, TUSD (each as $1), then the BNB market times BNBUSDT at the same minute.

## The drops table (`drops.csv`, decided from the announcements before any price was read)

146 rows: **72 Launchpools** (Sep 2020 BEL - Mar 2026 OPN, Binance numbers them 1-72), **66 HODLer Airdrops** (Jul 2024
BANANA - Jun 2026 OPG, numbered 1-66 by Binance) **plus 4 later rounds** (LAYER 2nd/3rd/4th, SHELL 2nd), and **4
Megadrops** (BB, LISTA, SOLV, KERNEL). Nothing after Jun 30, 2026 was announced in these catalogs. Per row: program,
token, announcement time, the reward period (farm, snapshot or Megadrop window), the announced listing time, the
tokens given to BNB holders, the eligible BNB, the split weight, tokens per BNB held, and the pump.fun flag.

**Tokens to BNB holders:** Launchpool: the BNB pool's reward only (the FDUSD/USDC/BUSD/other pools are not BNB
holders'). HODLer: the "HODLer Airdrops Token Rewards" (and "Nth Batch" for later rounds). Megadrop: the "Megadrop
Token Rewards". 1000CAT: the reward is stated in CAT and divided by 1,000 (Binance trades 1000CAT).

**The BNB denominator (eligible BNB):**
- Launchpool (70 of 72): **Binance's own figure**, the BNB pool's total staked on its Launchpool page.
- BEL, WING (Sep 2020, before the page existed): **assumed** = FLM's BNB pool (10.36 M BNB), the first one reported.
- HODLer Airdrops and Megadrops: **not stated by Binance.** Estimate: the median BNB pool of the 3 Launchpools nearest
  in time (since Dec 2023 BNB in Simple Earn, Flexible or Locked, counts in every Launchpool automatically, so the
  Launchpool BNB pool is the best public count of the same BNB). This gives 17.8 - 19.0 M BNB in 2024-26. The
  Megadrop estimate is generous in one way (only Locked BNB counts, so fewer BNB share it) and stingy in another
  (holders who also did the Web3 quests got a 1.5x multiplier and a bonus): I assume they cancel. Sensitivity lines:
  HODLer denominator +-25%, Megadrop yield x2 (reported, not tested).
- **Overlapping Launchpools:** Binance's rule for BNB Vault / Locked / Simple Earn positions: "equally allocated to
  each Launchpool project" running at the same time ("tokens can only be staked in one pool at a time"). So a pool's
  tokens per BNB held = reward / pool total x (the mean over its farm days of 1 / the number of BNB pools running
  that day). BEL and WING are not split (Binance said the same BNB earned both). Sensitivity: no split at all.
- Per-user caps (4% of a pool, hourly caps) never bind for $700-$2,000.

**Left out (stated, not counted):** Launchpad token sales (bought, not free), the second MOVE HODLer round (postponed
on 2025-05-07, not paid), the 2024 "subscribe BNB/SOL/ETH Locked Products to share N tokens" promotions (shared with
other coins), Simple Earn's own BNB interest (small; would only add to BNB's side), the "Earn programme" shares of later
LAYER rounds, and all Binance Alpha / Web3 wallet airdrops.

**Blinding.** A drop is excluded if its announcement mentions pump.fun / PumpSwap or any listed contract address
ends in "pump" (pump.fun's mint suffix). **Result: 0 of 146 excluded.** Every drop listed before 2026-10-17. Memecoins
not from pump.fun are kept (MEME: Ethereum, Memeland; DOGS: TON; 1000CAT: BNB Chain; PENGU: Solana, launched by
Pudgy Penguins); a line without these 4 is reported. Nothing about the owner's bot is opened.

## When it is known, paid and sold

- **Known:** at the announcement (always before trading starts for first rounds). Not needed for holding: a holder
  in Simple Earn gets every drop automatically. Needed only for variant 4 (the trailing yield signal).
- **Paid and sold.** T1 = the token's first Binance spot trade (the first 1-minute bar with volume, at or after the
  announced listing time minus 2 h when one was announced; it is checked against the announced time).
  - Tokens paid or accrued before T1 (all HODLer first rounds and Megadrops, and Launchpool farm hours before T1):
    **sold at the end of the first trading hour**: the close of the minute bar ending at T1 + 60 min.
  - Launchpool farm hours after T1 (many 2020-23 farms ran 30 days; some started after listing): the tokens of each
    UTC day are **sold at that day's close** (or at T1 + 60 min if that is later).
  - Tokens already trading when the HODLer airdrop is announced (later rounds; AVNT, ROBO, CHIP, AIGENSYN, GENIUS,
    OPG, whose spot listing was announced separately): **sold at the close of the UTC day after the announcement
    day.** If T1 is after the announcement, the first-hour rule applies.
  - A token with no Binance spot market by Nov 29, 2026 counts as worth 0 (and is listed).
- **Costs, fixed now:** a sale in the first hour: 0.1% fee + 0.5% slippage; a sale at a daily close or the day-1
  close: 0.1% + 0.2%. Proceeds buy BNB at that day's close: 0.1% + 0.05%. Buying BNB, BTC or SOL at the start: 0.15%
  each. A switch in variant 4: 0.15% out + 0.15% in. Stress line: slippage doubled. Practical-size line (reported,
  not tested): on a $2,000 BNB holding, a drop worth under $5 cannot be sold as an order (Binance's minimum) and is
  swept with "Convert small balance to BNB" at an assumed 2% fee.
- **Airdrop yield of a drop** = (tokens per BNB held x sale price x (1 - costs)) / BNB's close on the sale day.
  The yield of a year = the sum over its drops (and the compounded version from the simulation).

## The holds (daily simulation, month-end values)

- **BNB + airdrops:** buy BNB, keep it in Simple Earn; each drop's net proceeds buy more BNB at that day's close.
- **BNB alone**, **BTC**, **SOL staked** (SOL price x a 5% a year staking yield, compounded daily; the earlier
  studies' convention; reported, not tested). All start with 0.15% buying cost.
- Monthly returns, calendar months (UTC). Sharpe = mean monthly return / its standard deviation x sqrt(12) (cash at
  0, as in the other crypto studies). Worst drawdown on daily values.

## The variants (k = 5, fixed now)

| | Variant | Window scored | Compared with | Passes if |
|---|---|---|---|---|
| V1 | BNB + all airdrops, sold in the first hour | holdout Dec 2023 - Nov 2026 | BTC | higher CAGR **and** higher Sharpe, each P < 0.01 |
| V2 | the same | holdout | BNB alone | mean monthly gain over BNB alone > 0, P < 0.01 |
| V3 | BNB + airdrops sold at the day-1 close (T1 + 24 h) instead | holdout | BTC | as V1 |
| V4 | BNB + airdrops while the trailing 90-day airdrop yield >= X% a year, else BTC | holdout (X fit on Jan 2021 - Nov 2023) | BTC | as V1, **and** random timing P < 0.01 |
| V5 | BNB + all airdrops in the HODLer era alone | Jul 2024 (first HODLer airdrop) - Nov 2026 | BTC | as V1 |

- **V2 will almost surely pass:** the tokens are free and the cost of selling is small, so the gain over BNB alone
  is positive in nearly every month with a drop. A V2 pass only says the yield is real (keep BNB in Simple Earn if
  you hold BNB anyway); it does **not** say BNB is a better hold. Lock-ups cost nothing in a buy-and-hold (Simple
  Earn Flexible and Launchpool can be left at any time; only Megadrop needs 30-120 day locks); their cost is that you
  cannot sell in a crash, which a hold does not do. Reported in words, not modelled.
- **V4's signal:** at each month end, Y = the sum of the drops' net yields with a sale in the last 90 days x 365/90.
  If Y >= X, hold BNB (+ airdrops) next month, else BTC. X is chosen from {0, 2.5, 5, 7.5, 10, 15, 20, 30, 40, 60}%
  as the one with the best Sharpe on Jan 2021 - Nov 2023 (decisions from Dec 31, 2020, the first month end with 90
  days of history; ties: the smaller X), frozen in `frozen.json` before the holdout is scored. X = 0 is V1.
- **Time split:** discovery Sep 2020 - Nov 2023 (fits X; first look at everything). Holdout Dec 1, 2023 - Nov 29,
  2026 (36 months, the last one 29 days), scored once.

## The bar and the nulls

- **P (block bootstrap):** paired circular block bootstrap over calendar months (blocks of 3 months, 10,000
  resamples, seed 20261130), one-sided and centred: P = (1 + #{d* - d >= d}) / 10,001, for d = the CAGR gap and the
  Sharpe gap (V2: the mean monthly return gap). **Level: 0.05 / 5 = 0.01.** A variant passes only if every one of its
  P's is below 0.01 and every gap is positive.
- **Uncentred position (reported for every variant):** the share of the same resampled histories in which the
  benchmark did at least as well (gap <= 0).
- **Nulls:** holding BTC (V1, V3, V4, V5); holding BNB alone (V2); **random sale times within day 1:** for every
  first-hour sale, 1,000 draws of a random minute in (T1, T1 + 24 h] (seed 7): the share of draws whose holdout
  airdrop yield is at least the first-hour rule's (and the day-1 close's) is reported. **Random timing (V4):** 10,000
  random choices of the same number of BNB months within the holdout (seed 11); P_rand = (1 + # with a CAGR >= the
  rule's) / 10,001.
- Nothing passes on luck alone: anything that passes still needs a registered forward paper test (the owner's yes).

## What gets reported (RESULTS.md, results.json, yields.csv)

1. The airdrop yield per year (% of BNB), by program; the drops per year; the eligible BNB per year (how it changed as
   more BNB was staked); the best and worst 10 drops (% of BNB, $ per BNB); first hour vs day-1 close vs random
   sale times.
2. BNB + airdrops vs BNB alone, BTC and SOL staked: CAGR, Sharpe, worst drawdown, $2,000 at the start becomes ...,
   on the full window (Sep 2020 - Nov 2026, descriptive), discovery and holdout; the verdict table for V1-V5.
3. Sensitivities (reported, not tested): stress slippage, HODLer denominator +-25%, Megadrop x2, no Launchpool split,
   without the 4 memecoin drops, practical-size ($2,000) dust costs.
4. What it takes in practice with $700-$2,000 (account, KYC, excluded countries in general terms, Simple Earn,
   Megadrop locks, tiny amounts, taxes in general terms), and the comparison with staking SOL (~5% a year) and the
   memecoin rule (~-5% a trade).
5. If something other than V2 passes: a forward paper test (proposal only, nothing built).

## Files

`get.py` (one gentle download), `fetch_cms.py` (lists, texts, Launchpool page), `cms_text.py` (text from the CMS
trees), `parse_drops.py` (drops.csv), `fetch_prices.py` (klines), `score.py` (yields, holds, variants, bootstrap),
`report.py` (tables). Raw downloads stay in the scratch folder and are deleted at the end.

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| 2026-11-30 22:58 | **BEL's listing time corrected** to 2020-09-15 08:00 UTC: Binance brought trading forward a day ("Bella Protocol (BEL) Trading Start Time Brought Forward to 2020/09/15", 2020-09-14). Found because the fetcher's first-trade search (bar times and volumes only) saw BEL trading before the announced time minus 2 h. A title search for other "brought forward" notices among the 146 drops found none (postponements are handled by the first-trade rule). | Yes: no price had been read or printed. |
| 2026-11-30 23:00 | The discovery stage ran (Sep 2020 - Nov 2023): V4's X = 2.5% a year, frozen in `frozen.json` (commit 3b648f5). I then read the discovery tables. | - (discovery only) |
| 2026-11-30 23:00 | **The holdout was scored, once** (`score.py --stage holdout`). Nothing was changed or re-run afterwards. | - |
