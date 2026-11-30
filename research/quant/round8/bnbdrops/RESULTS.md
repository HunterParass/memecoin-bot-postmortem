# BNB plus its free airdrops vs holding BTC: results (scored Nov 30, 2026)

## The answer

1. **No. BNB plus its airdrops did not beat BTC by more than luck.** On the test years (Dec 2023 - Nov 2026),
   $2,000 in BNB, selling every free token in its first hour, became **$7,302**. BTC made **$3,177**, BNB alone
   **$4,871**, staked SOL **$2,783**. That gap looks huge, but BNB swings so much that 3 years can't prove it
   (P = 0.15; the bar was 0.01). 0 of the 4 "beat BTC" tests passed; the closest had P = 0.07.
2. **The airdrops were real money, then they almost vanished.** Free tokens added (as % of the BNB you held):
   **11%** (Sep-Dec 2020), **7%** (2021), **2%** (2022), **11%** (2023), **26%** (2024), **9%** (2025),
   **0.3%** (2026 to Nov 29). Per BNB: **$128 in 2024, $68 in 2025, $2 in 2026.** In the last 12 months, $2,000 of
   BNB earned about **$6** from them.
3. **Why it shrank:** about 2.5 times as much BNB now shares each drop (about 7 million BNB in 2020-23, 18-19 million
   since Dec 2023, when all BNB in Simple Earn started counting), and the drops got smaller. An early-2024 Launchpool
   paid about 1-3% of your BNB; a late-2025 HODLer airdrop about 0.02-0.1%. No drop was announced from July to
   November 2026.
4. **When you sell barely matters.** Selling in the first hour gave +40.8% (summed over the test years), the day-1
   close +39.7%, a random minute of day 1 about +40.3%.
5. **The one "pass" is automatic:** BNB with airdrops beat BNB alone (+1.3% a month, P = 0.007), because free tokens
   can't lose. It only means: if you hold BNB on Binance anyway, keep it in Simple Earn.

**What it means for the owner:** the BNB airdrop was a good bonus in 2020-2024 and is now close to zero (0.3% a
year). Buying BNB for it today is just a bet on BNB's price, which fell 36% in 2026. It does not beat holding BTC.

**Next action for you: none.**

## How it was done

- **The drops** (`drops.csv`, decided from Binance's own announcements before any price was read): every Launchpool
  (72, Sep 2020 BEL - Mar 2026 OPN), every HODLer Airdrop (66, Jul 2024 BANANA - Jun 2026 OPG, plus 4 later rounds of
  LAYER and SHELL) and every Megadrop (4: BB, LISTA, SOLV, KERNEL). 146 in all. Binance numbers its projects, and the
  numbering has no gaps, so none were missed.
- **Tokens to BNB holders:** Launchpool: only the BNB pool's reward. HODLer and Megadrop: the stated reward.
- **The BNB they were shared among:** Launchpool: Binance's own pool total from its Launchpool page (70 of 72;
  BEL and WING assumed equal to FLM's 10.4 M). HODLer and Megadrop: not published, so estimated as the BNB in the
  nearest Launchpools (17.8 - 19.0 M BNB). Overlapping Launchpools split your BNB equally (Binance's rule).
- **Sale:** at the end of the first hour of Binance spot trading, after a 0.1% fee and 0.5% slippage. Launchpool
  tokens farmed after trading started: sold at each day's close (0.1% + 0.2%). Tokens already trading when
  airdropped: sold at the next day's close. The dollars bought more BNB that day (0.15%).
- **The holds:** $2,000 into BNB + airdrops, BNB alone, BTC, SOL staked at 5% a year; daily, scored by month.
- **The split:** discovery Sep 2020 - Nov 2023 (fixed V4's threshold); test years Dec 2023 - Nov 2026, scored once.
- **The bar (k = 5 tests):** beat BTC on yearly growth **and** Sharpe, each with P < 0.01 (paired block bootstrap
  over months, blocks of 3, 10,000 resamples); V2: beat BNB alone with P < 0.01; V4 also had to beat random timing.

## Results

**The airdrop yield by year** (% of BNB held, net of costs; `TABLES.md` section 1)

| Year | Drops | Launchpool | HODLer | Megadrop | Total | $ per BNB | BNB shared (median, M) | BNB's price | BTC's |
|---|---|---|---|---|---|---|---|---|---|
| 2020 (Sep-Dec) | 14 | 11.2% | - | - | **11.2%** | $3.6 | 7.8 | +172% | +302% |
| 2021 | 20 | 7.2% | - | - | **7.2%** | $26 | 7.5 | +1269% | +60% |
| 2022 | 5 | 1.6% | - | - | **1.6%** | $3.9 | 6.9 | -52% | -64% |
| 2023 | 10 | 11.1% | - | - | **11.1%** | $29 | 7.0 | +27% | +156% |
| 2024 | 28 | 21.0% | 3.4% | 1.3% | **25.7%** | $128 | 18.2 | +125% | +121% |
| 2025 | 69 | 1.7% | 7.0% | 0.8% | **9.4%** | $68 | 19.0 | +23% | -6% |
| 2026 (to Nov 29) | 8 | 0.1% | 0.2% | 0.0% | **0.3%** | $2.1 | 17.8 | -36% | -32% |

("Drops" counts sales in the year; "$ per BNB" counts drops by their first sale. 2021's and 2022's counts differ a
little between the two because 30-60 day farms crossed the new year.)

- **The best drops** were the early Launchpools: BEL (Sep 2020) paid **5.2%** of your BNB in one go (its BNB pool size
  is an assumption), ACE (Dec 2023) 3.2%, ALT 2.8%, PIXEL 2.5%, XVS 2.3%, NFP 2.2%. The best HODLer airdrops: BERA
  (Feb 2025) 1.2%, MOVE (Dec 2024) 1.1%.
- **The worst** were late-2025 and 2026 HODLer airdrops: OPG 0.008%, TURTLE 0.011%, CHIP 0.014%, several near 0.02%
  (a few cents to 20 cents per BNB). A typical HODLer airdrop paid **0.07%** of BNB; a typical Launchpool 0.47%.
- **Dec 2023 - Jun 2024 alone** (18 drops) paid 24% of BNB: most of the test years' bonus came in those 7 months.

**The holds, $2,000 at the start** (`TABLES.md` section 2)

| Window | BNB + airdrops | BNB alone | BTC | SOL staked |
|---|---|---|---|---|
| Full, Sep 2020 - Nov 2026 (descriptive) | **$92,787** (+85%/yr, worst fall -70%) | $47,890 | $10,288 | $40,769 |
| Discovery, Sep 2020 - Nov 2023 | $25,377 | $19,636 | $6,467 | $29,254 |
| **Test years, Dec 2023 - Nov 2026** | **$7,302** (+54%/yr, Sharpe 1.01, worst -58%) | $4,871 (+35%) | $3,177 (+17%, Sharpe 0.54, -53%) | $2,783 (+12%, -75%) |
| HODLer era, Jul 2024 - Nov 2026 | $2,249 (+5%/yr) | $1,904 | $1,909 | $1,094 |

**The verdicts** (test years; bar P < 0.01)

| Variant | Gap in yearly growth vs benchmark | P | Gap in Sharpe | P | Benchmark as good (uncentred) | Passes? |
|---|---|---|---|---|---|---|
| V1 BNB + airdrops vs BTC | +37.3 points | 0.15 | +0.47 | 0.10 | 8.5% / 8.3% of resampled histories | no |
| V2 vs BNB alone | +1.27% a month | 0.007 | | | 0% | yes (automatic) |
| V3 sold at the day-1 close, vs BTC | +36.7 points | 0.15 | +0.46 | 0.11 | 9.0% / 8.8% | no |
| V4 BNB while the 90-day airdrop yield >= 2.5%/yr, else BTC | +40.3 points | 0.13 | +0.51 | 0.07 | 5.5% / 5.4%; random timing P 0.10 | no |
| V5 HODLer era (Jul 2024 - Nov 2026) vs BTC | +6.9 points | 0.34 | +0.15 | 0.39 | 38.7% / 35.8% | no |

- V4's threshold (2.5% a year) was picked on 2021-2023. On the test years it held BNB for 25 months and switched to
  BTC in January 2026, when the airdrop yield dried up: $2,000 became $7,738. Random switching with the same 25 BNB
  months did as well 10% of the time.
- In the HODLer era alone (29 months), BNB + airdrops beat BTC by 7 points a year ($2,249 vs $1,909); the airdrops
  themselves added $345 over BNB alone.
- Selling time (holdout, summed yield): first hour +40.8%, day-1 close +39.7%, a random minute of day 1: median
  +40.3% (10th-90th: +39.6% to +41.1%); 20% of random draws beat the first hour.
- Sensitivities (test years; reported, not tested): slippage doubled $7,287; HODLer BNB estimate +25% $7,150 or -25%
  $7,562; Megadrop yield x2 $7,457; no Launchpool split $7,317; without the 4 memecoin drops (MEME, DOGS, 1000CAT,
  PENGU) $7,189; the $2,000 holder's tiny drops swept at a 2% fee $7,301 (43 of 126 sales were under $5). None
  changes a verdict.

## Compared with the alternatives

- **Holding BTC:** BNB + airdrops ended well ahead on the test years and over 2020-2026, but BNB and BTC take turns
  (BNB +1269% vs BTC +60% in 2021; BTC +156% vs BNB +27% in 2023), so 3 years can't separate skill from luck. Both
  fell about a third in 2026.
- **Staking SOL (~5% a year):** SOL staked turned $2,000 into $2,783 on the test years (and $40,769 over 2020-2026,
  with a -96% fall on the way). The BNB airdrop paid more than SOL's 5% in 2020, 2021, 2023, 2024 and 2025, and far
  less in 2022 (1.6%) and 2026 (0.3%).
- **The memecoin rule (about -5% a trade):** this is not a trading rule at all; the airdrop is a small, free top-up
  on a coin you hold. It can't fix a losing trading rule.

## What it would take in practice ($700 - $2,000)

- **A Binance.com account with ID verification (KYC).** Many places are excluded. The 2026 HODLer Airdrop
  announcements exclude residents of the US, the UK, Canada, Australia, New Zealand, Japan, Hong Kong, the
  Netherlands, Cyprus, Russia and a few sanctioned places; Launchpool's list was shorter. Lists change.
- **Buy BNB and subscribe it to Simple Earn (Flexible).** That alone makes you eligible for HODLer Airdrops and every
  Launchpool since 2024, and you can redeem any day. Megadrop needs Locked Products (30-120 days, no selling during
  the lock); there were only 4 Megadrops. At least 0.01 BNB must be in at each snapshot.
- **The tokens arrive by themselves** in the Spot wallet, usually before trading opens; selling means placing an
  order when trading starts (about 6 times a month in 2025, about once every 6 weeks in 2026).
- **The amounts are tiny for a small holder.** On $2,000 of BNB, 43 of the 126 sales on the test years were under
  Binance's ~$5 minimum order and must be swept with "Convert small balance to BNB" (assumed 2% fee). Today a drop is
  worth cents to a few dollars.
- **Risks not in the numbers:** BNB's price swings dwarf the yield; the coins sit on an exchange (if it fails or
  freezes, they are gone, as with FTX in 2022); Binance can change or stop the programmes any time; airdrops are often
  taxed as income when received, depending on the country.

## Honesty: what was tried and seen when

- **Tried:** 5 tests, fixed in `PLAN.md` before any price was read (commit df17a22, 22:33 UTC). V4's threshold was
  chosen from 10 values on 2021-2023 only and frozen (`frozen.json`, commit 3b648f5, 23:00 UTC). The test years were
  scored once at 23:00 UTC. Nothing was re-run or changed after that.
- **Seen before the plan:** the announcement texts and Binance's Launchpool pool sizes (no prices), and general
  knowledge of BNB, BTC and SOL price paths up to about mid-2026 (see PLAN.md).
- **One amendment, before any price was read:** BEL's listing time corrected to Sep 15, 2020 (Binance brought it
  forward a day; found while locating the first trade).
- **Blinding:** the pump.fun rule (any pump.fun mention or contract ending in "pump") excluded **0 of 146** drops;
  every drop listed before Oct 17, 2026. Four memecoins not from pump.fun were kept (MEME, DOGS, 1000CAT, PENGU);
  without them the result barely moves. Nothing about the owner's bot was opened.
- **V2 passing was predicted in the plan** (free tokens can't lose): it is not a trading edge.

## Limits

- **The BNB that shares HODLer and Megadrop airdrops is an estimate** (Binance doesn't publish it). +-25% moves the
  test years' result by 1-2 points a year. BEL's and WING's pool sizes are assumptions too (BEL is the biggest
  drop in the table).
- Pool sizes are one number per pool, not hour by hour. Megadrop quest bonuses are ignored. Simple Earn's own BNB
  interest is not counted (it would add a little to the BNB side).
- **Only 36 test months, and BNB is very volatile:** a real 37-point-a-year gap still reads P = 0.15. A longer future
  record might separate them, but the airdrop part that made BNB different has dried up.
- V4 works month by month, so it credits a month's sales to whoever holds BNB that month even when the tokens were
  earned a few days earlier.
- Prices are Binance's own spot markets; the first-hour slippage (0.5%) is assumed, and doubling it changes little.
- Only four announcement catalogs were read; any drop announced elsewhere is missing (Binance's numbering suggests
  none).

## Sources

- Binance announcement lists (public, keyless): `https://www.binance.com/bapi/composite/v1/public/cms/article/list/query?type=1&catalogId=48&pageNo=1&pageSize=50` (catalogs 48, 49, 93, 128).
- Announcement texts: `https://www.binance.com/bapi/composite/v1/public/cms/article/detail/query?articleCode=<code>`,
  on the web `https://www.binance.com/en/support/announcement/detail/<code>` (codes in `drops.csv`).
- Binance Launchpool page data (completed projects and pool totals):
  `https://www.binance.com/bapi/earn/v1/friendly/launchpool/project/listV3?pageIndex=1&pageSize=20`.
- Prices: Binance's public data archive, `https://data.binance.vision/data/spot/monthly/klines/<SYMBOL>/1d/` and
  `https://data.binance.vision/data/spot/daily/klines/<SYMBOL>/1m/`.

## Files and how to rerun

In `research/quant/round8/bnbdrops/`: `PLAN.md` (fixed before any price; Amendments at the end), `drops.csv` (the
146 drops), `fetch_log.csv` (each token's market and first trade), `frozen.json` (V4's threshold),
`results_discovery.json` and `yields_discovery.csv` (the discovery look), `results.json`, `yields.csv` (every drop's
dollars and % per BNB), `TABLES.md`; scripts `get.py`, `fetch_cms.py`, `cms_text.py`, `parse_drops.py`,
`fetch_prices.py`, `score.py`, `report.py`, `selftest.py`. Raw downloads were kept only in the scratch folder and
deleted.

```
S=<scratch folder>; PY="/home/user/ClaudeBot/.venv/bin/python -I"
$PY fetch_cms.py --out $S/cms --what lpool; $PY fetch_cms.py --out $S/cms --what list
$PY fetch_cms.py --out $S/cms --what detail; $PY cms_text.py $S/cms; $PY parse_drops.py $S/cms drops.csv
$PY fetch_prices.py --raw $S/binance_vision --out $S/compact --what daily
$PY fetch_prices.py --raw $S/binance_vision --out $S/compact --what tokens
$PY score.py --compact $S/compact --stage discovery; $PY score.py --compact $S/compact --stage holdout
$PY report.py --compact $S/compact; $PY selftest.py
```
