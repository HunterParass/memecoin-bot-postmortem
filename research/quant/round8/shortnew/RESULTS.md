# Shorting new Binance listings on the perpetual: results (Dec 1, 2026)

## The answer

1. **One rule passed the strict bar, just.** Short a new Binance listing's perpetual at the close of its 2nd day,
   at 1x, and buy back 7 days later. On the 3 test years (Dec 2023 - Oct 2026): **168 shorts, +7.2% a trade on
   average** after fees, slippage and funding (half made more than +13.8%; 74% won). Shorting random older coins on
   the same days made only +0.8%. Chance of luck: P = 0.0085 (the bar was 0.01). The other 4 versions failed.
2. **The catch: about 1 short in 20 is wiped out.** 9 of 168 shorts lost 100% of their margin when the coin
   roughly doubled (SOMI went from $0.45 to $1.16 in 3 days in Sep 2025). If you put all your money in each short,
   the first wipe-out takes everything: **$2,000 becomes $0.** With 10% of the account per short (a size picked
   after the fact), $2,000 became **$5,665** (worst fall -29%); BTC made $4,113 over the same time, staked SOL
   about $3,715.
3. **It is a thin pass.** Entering one day later, or assuming a slightly earlier wipe-out point, gives P = 0.02:
   a fail. In 2020-2023 the same rule made +6.4% a trade (P = 0.07) and lost money in 2023 (-5.7%). The fall of new
   listings was already known from an earlier test, so these "unseen" years were not fully unseen.
4. **Shorts usually pay to stay in.** On average a 7-day short paid 1.2% of its size in funding; the worst paid
   22% in one week (SENT, Jan 2026). Holding 30 days earned more (+11.8%) but 1 in 8 shorts were wiped out, and it
   did not beat random shorts clearly enough (P 0.02). The weekly basket was wiped out in March 2024 (ETHFI).
5. **What new listings do:** from the day-2 close, the typical new coin was down 16% after a week, 31% after a
   month and 39% after two months (Dec 2023 - Oct 2026). About 1 in 5 went the other way, some by 2-3x.

**What it means for the owner.** This is one of very few passes in 36+ tests (the others: a 1-second listing bot
no home setup can match, and a merger fund that only beat T-bills). New Binance coins tend to slide for weeks after
the listing pop, and a small, short-lived short catches some of it. But it
passed by a hair, only in the exact form fixed in advance, and its losses come as sudden 100% wipe-outs. With
hundreds of tries across the project, a fluke pass is expected now and then. Your standing rule applies: no money
before a paper test. Even then it would mean a Binance futures account and shorting, which has risks the memecoin
bot doesn't (below).

**Next action for you: one yes/no, no rush.** Do you want a no-money paper test of rule 1 (sketched at the end)?
Nothing is built until you say yes.

## How it was done

- **Plan first.** `PLAN.md` was committed (0048dd0) before any price was downloaded: the question, data,
  definitions, costs, the 5 tests, nulls, time split and bar. Later changes are in its Amendments table.
- **Listings.** Round 6's list of new Binance spot listings (`research/quant/round6/altmom/`): a coin's first
  Binance day is its USDT pair's first day; renames and swaps already removed. Fit: Jan 2020 - Nov 2023 (202
  listings). Scored: Dec 2023 - Oct 16, 2026 (172 listings).
- **Blinding.** ACT and PNUT were left out (pump.fun tokens, named in Binance's own announcements). 21 more pump.fun
  or doubtful tickers were never used as null coins (`blinding.json`). The list already stops at Oct 16, 2026, so
  the date rule removed nothing more. Nothing about the owner's bot was opened.
- **Perps.** Binance USD-M daily candles and every funding payment, from data.binance.vision's monthly files.
  - Scored listings: 168 of 170 had a perp within 30 days. **73 had one before the spot listing** (pre-market),
    85 the same day, 10 within 30 days, 2 never.
  - Fit listings: only 57 of 202 had one within 30 days (1 before, 15 same day, 41 within 30 days); 98 got one
    later and 47 never. 56 were tradable (FIL failed the 10% perp/spot price check).
- **The trade.** Short at the close of day 2 after the spot listing (or of the perp's first full day, if the perp
  came later, within 30 days). 1x, isolated margin in USDT. Funding received or paid at every settlement.
  **Liquidation** when a day's high reaches about 1.9x the entry (5% maintenance margin, funding paid included):
  the trade loses 100% of its margin. Costs: 0.05% fee a side plus slippage by volume (0.02-0.25%), doubled in a
  perp's first 7 days and for forced exits.
- **The 5 frozen tests (k = 5, all 1x):** (1) hold 7 days; (2) hold 30 days; (3) only coins with heavy unlocks ahead
  or a low float (DefiLlama's schedules); (4) a stop at +50%; (5) an equal-weight weekly basket of all shorts.
  The fit years picked the hold for 3 and 4 (30 days each) and the basket window (7 days): `frozen.json`, commit
  2cfb61c, before any scored listing was computed.
- **Nulls.** (a) Each month 10 random established perps (12+ months old; no stablecoins, indexes or pump.fun
  tokens), shorted with the same rule on the same days. (b) T-bills over the same days.
- **The bar.** All of: mean per trade minus T-bills > 0 with P < 0.01; beats the random shorts with P < 0.01 **and**
  fewer than 1% of random paths (one random old coin per trade, 10,000 paths) as good; 30+ trades. P from a block
  bootstrap over listing months (10,000 draws). Liquidations always count as -100%.

## Results

### The five frozen tests (scored listings, Dec 2023 - Oct 2026)

| Test | Shorts | Mean a trade | Median | Won | Wiped out | Random old coins | P vs T-bills | P vs random | Random paths as good | Pass? |
|---|---|---|---|---|---|---|---|---|---|---|
| 1. Short 7 days | 168 | **+7.2%** | +13.8% | 74% | 9 | +0.8% | **0.0085** | **0.0026** | 0.0000 | **yes** |
| 2. Short 30 days | 168 | +11.8% | +26.1% | 74% | 21 | +4.1% | 0.0036 | 0.023 | 0.0000 | no |
| 3. Heavy unlocks / low float only (30 days) | 43 | +8.4% | +16.4% | 67% | 3 | -1.6% | 0.17 | 0.045 | 0.0003 | no |
| 4. Stop at +50% (30 days) | 168 | +12.7% | +25.3% | 70% | 0 (41 stops) | +4.8% | 0.0016 | 0.013 | 0.0000 | no |
| 5. Weekly basket (7-day window) | 91 weeks | -0.23% a week | | | wiped out Mar 2024 | +0.64% a week | 0.66 | 0.80 | 1.00 | no |

Returns are on the margin, after fees, slippage and funding. "Random paths as good": the share of 10,000 random
old-coin short paths whose average was at least the rule's (the uncentred position).

**Same tests in the fit years (Jan 2020 - Nov 2023, 56 shorts, about 1 a month):** 7 days +6.4% (median +12.0%,
P 0.07, 3 wiped out); 30 days +10.3% (P 0.10, 8 wiped out); unlocks/low float +7.6% (25 shorts, P 0.25); stop
+10.6% (P 0.04); both baskets wiped out (Aug 2021 and Jan 2021). Same direction, not significant.

**Test 1 by year (context, after scoring):** 2024 +2.8% a trade (52 shorts, 2 wiped out), 2025 +10.7% (89, 6),
2026 +3.8% (22, 1). Fit years: 2020 +15.1%, 2021 +9.2%, 2022 +9.8%, 2023 -5.7%. Without its best 5% of trades:
+5.0%. Entered one day later: +6.4% (P 0.02). With a 10% maintenance margin (wipe-out at ~1.8x): +6.3%, 12 wiped
out (P 0.02). So the pass holds only at the exact rule fixed in advance.

Every option (2x, no funding, double costs, perp timing, the 7-day stop) is in `TABLES.md`. Two worth knowing:
the 7-day short with the +50% stop made +8.0% (P 0.003 vs T-bills, 0.0006 vs random), but the fit years chose 30
days for the stop test, so it was **not** one of the 5 tests and can't count. At **2x**, 24 of 168 7-day shorts
were wiped out; the +50% stop never helps at 2x because the wipe-out comes first (~1.43x).

### The average path of a new listing (from the day-2 close)

| Days after | Scored: mean | Scored: median | Below the start | Fit: mean | Fit: median |
|---|---|---|---|---|---|
| 1 | -1.6% | -1.7% | 57% | -3.9% | -4.7% |
| 7 | -10.1% | -16.2% | 76% | -4.3% | -13.4% |
| 14 | -14.3% | -20.6% | 73% | -6.8% | -18.1% |
| 30 | -17.5% | -31.4% | 78% | +5.8% | -23.7% |
| 60 | -25.5% | -39.4% | 81% | +6.8% | -31.8% |

Spot prices, 170 scored and 202 fit listings; the perp path from the entry is almost the same (`TABLES.md`). The
first day's close was a median 7-9% above the day-2 close. In the fit years the mean turns positive after a month
while the median keeps falling: a few coins ran 2-10x in the 2020-2021 boom. That is the squeeze risk.

### The worst squeezes (scored, 7-day shorts)

| Coin | Short at the close of | Highest / entry | Result |
|---|---|---|---|
| SOMI | Sep 3, 2025 | 2.57x | wiped out |
| AVNT | Sep 16, 2025 | 2.44x | wiped out |
| 币安人生 | Jan 8, 2026 | 2.17x | wiped out |
| NEIRO | Sep 17, 2024 | 2.00x | wiped out |
| KAITO | Feb 21, 2025 | 1.99x | wiped out (and paid 9.6% funding) |
| A2Z, KITE, AIXBT, XAI | Jul 2025, Nov 2025, Jan 2025, Jan 2024 | 1.91-1.97x | wiped out |
| KAT | Mar 19, 2026 | 1.85x | -35% |

Held 30 days, the worst was ETHFI (Mar 2024, 2.88x); 21 of 168 were wiped out. Fit years: ORDI, CYBER and RAY were
wiped out within a week; TIA (Nov 2023) went 2.34x within a month.

### Funding paid by shorts

7-day shorts: mean -1.2% of the position (paid), median +0.02%, worst -22.5% (SENT, Jan 2026, funding every hour
at up to -2%); half the shorts paid on balance. 30-day shorts: mean -2.1%, worst -33.6%. Without funding, test 1
would have made +8.3% a trade instead of +7.2%. New perps often switch to 1-hour or 4-hour funding when crowded.

### Trades a month and dollars on $2,000

- **Trades:** 4.8 a month in the scored years (168 in 35 months); about 1 a month in 2020-2023.
- **Test 1, all money in one short at a time:** **$0** (the first wipe-out ends it).
- **Test 1, 10% of the account per short** (context, after scoring; shorts may overlap): **$5,665**, worst fall -29%.
  5% per short: $3,507 (-15%). 20%: $10,934 (-52%). 50%: $4,658 (-87%). Fit years at 10%: $2,747 (-17%).
- **Test 4 (stop, 30 days), one at a time:** $91,910 from 30 trades, but it failed the random-shorts bar (P 0.013).
- **Test 5, the basket:** $0 (wiped out in the week of Mar 25, 2024 when ETHFI was its only member and rose ~2x).

## Compared with the other options (Dec 1, 2023 - Oct 31, 2026, $2,000)

| Option | $2,000 becomes | Note |
|---|---|---|
| Rule 1, 10% per short | $5,665 | worst fall -29%; chosen sizing is hindsight (context) |
| Rule 1, all in each short | $0 | first wipe-out |
| Hold BTC | $4,113 | |
| Hold SOL | $3,222 | about $3,715 with ~5% a year staking |
| T-bills | $2,275 | |
| The memecoin rule | loses about 5% a trade | |

## What it would take in practice ($700-$2,000, no country assumed)

- A Binance account with USD-M futures enabled (identity checks; futures are not offered in some countries) and
  USDT as margin. This study opened nothing.
- About 5 new listings a month. For each: at 00:00 UTC two days after the listing day, open a 1x isolated short with
  a small slice (10% of $700-$2,000 is $70-$200; Binance's minimum order is a few dollars on most new perps).
  Close it 7 days later at 00:00 UTC. About 10 minutes a trade, at fixed times (00:00 UTC is evening in the
  Americas, morning in Asia).
- Expect: most weeks a small gain, about 1 in 20 shorts lost completely, funding charges most weeks, and taxes on
  every trade where you live.

## A paper test, if you want one (proposal only; nothing built)

- **What:** every new Binance spot listing (USDT, the coin's first Binance day, not pump.fun) whose USD-M perp
  trades at the day-2 close. Paper-short at that 00:00 UTC close, 1x, 10% of a paper account; cover 7 days later.
- **Record from public data (no account):** entry and exit closes, every funding payment, daily highs (wipe-out at
  ~1.9x), volume; the same short on 10 random established perps a month (fixed seed); T-bills.
- **How long:** 60 paper shorts, about a year at ~5 a month; a look at 30.
- **Bar, fixed before the first trade:** mean per trade minus T-bills > 0 with P < 0.05, beats the random shorts
  with P < 0.05, at most 10% of shorts wiped out; stop early if the paper account falls 30%.

**Risk warning in plain English.** A short loses when the price rises, and a price can rise without limit. At 1x
with isolated margin, Binance closes your short when the coin roughly doubles, and you lose all the money you put
into that short (here 1 short in 20, often within days). Squeezes come fast, and funding then makes shorts pay
(up to 22% in a week). All your money sits on the exchange: if it freezes withdrawals (FTX, Nov 2022), you can
lose all of it. Rules, fees, listing styles and the market can change: the last 3 years were bad for altcoins, and
in a boom like 2020-2021 new coins can run up for weeks.

## Honesty: variants, and what was seen when

- **5 frozen tests**, k = 5, bar P < 0.01. Every option computed is reported in `TABLES.md` (2x, stops at 7 and 30
  days, no funding, double costs, by perp timing, both basket windows), including the ones that look better.
- **Known before the plan (0048dd0, ~23:15 UTC Nov 30):** round 6's result that new listings fell in these scored
  years on spot (a buyer lost 8.7% a trade over a similar week), and round 7's finding that heavily vesting coins
  lag. The brief itself came from those results. So the scored years tested the size of the edge after funding,
  squeezes and costs, and against random shorts, but not its direction blind.
- **After the plan, before any return:** blinding decisions, the null pool's Jan 2020 start (funding files begin
  then), five perps fetched in a second pass (a name filter was too strict), FIL out by the price check.
- **Fit run:** a bug was found (a basket week could lose slightly more than 100%); fixed, the fit rerun, then the
  freeze (2cfb61c). **Scored run once** (Dec 1, ~01:00 UTC). Then, as context only: the 60-day paths, benchmarks
  and `context.py` (by year, later entry, harsher liquidation, sizing). No setting changed after scoring.
- With 36+ studies and hundreds of tests in this project, one pass at P = 0.0085 is not proof. Hence the paper test.

## Limits

- **Daily candles.** A wipe-out is judged on the day's high (last trade, which wicks higher than Binance's mark
  price: conservative), but the hour of a stop or funding payment within a day is approximated.
- **The wipe-out point** depends on Binance's maintenance margin for each coin; 5% was assumed. At 10% the result
  is +6.3% and P 0.02.
- **Slippage is a model by volume**, not an order book. At $70-$200 a short it should be small; much larger sizes
  would move these thin new perps.
- **Funding data ends Oct 31, 2026** (no November file yet), so trades had to end by then. ICP's perp has no
  funding files for its window (counted as 0).
- **The null** uses 10 random established perps a month, not all of them; 13 of 1,680 null trades lacked data.
- **Test 3** uses DefiLlama's schedules as they are today (later revisions could leak into the past); it covered
  70 of 168 scored listings and failed anyway.
- **3 scored years**, mostly falling altcoin markets (an equal mix of liquid altcoins lost about 55% a year in
  round 6). In a strong market the squeezes would be more frequent.

## Sources

- Binance USD-M perpetual daily klines and funding rates: https://data.binance.vision (`data/futures/um/monthly/`)
- Binance spot daily klines: https://data-api.binance.vision/api/v3/klines
- US T-bills (13-week, coupon equivalent): https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2026/all?type=daily_treasury_bill_rates&field_tdr_date_value=2026&page&_format=csv
- Unlock schedules: DefiLlama's public emissions files, https://defillama-datasets.llama.fi/emissions/<slug>
- Blinding check: CoinGecko's coin list with addresses, https://api.coingecko.com/api/v3/coins/list?include_platform=true
- Earlier studies reused: `research/quant/round6/altmom/` (listings, renames), `research/quant/round7/unlocks/`
  (DefiLlama name map, method), `research/quant/round7/listings/events.csv` (Binance announcement titles).

## Files and rerun

In `research/quant/round8/shortnew/`: `PLAN.md` (plan and amendments), `RESULTS.md` (this), `TABLES.md` (every
option, both periods, squeezes, paths, benchmarks), `frozen.json`, `results_fit.json`, `results_scored.json`,
`trades_fit.csv`, `trades_score.csv` (every 1x trade with its null), `paths.json`, `context.json`,
`listings.csv`, `listings_entry.csv` (perp timing and entry day per listing), `null_draws.json`, `blinding.json`,
`data_checks.json`; scripts `common.py`, `fetch.py`, `universe.py`, `blinding.py`, `prepare.py`, `engine.py`,
`study.py`, `context.py`, `report.py`, `selftest.py`.

Rerun (Python with `-I`; downloads go to `R8SN_SCRATCH`, default the scratchpad's `r8shortnew/`; about 2 hours of
downloads at one request a second, under a minute of computing):

```
python -I selftest.py
python -I fetch.py meta && python -I universe.py
python -I fetch.py gecko && python -I blinding.py          # decisions are in blinding.json
python -I prepare.py lists
python -I fetch.py months <scratch>/work/listing_perps.txt
python -I prepare.py perpplan && python -I fetch.py perps <scratch>/work/perpplan.json
python -I fetch.py spot <scratch>/work/spot_symbols.txt
python -I fetch.py llama <scratch>/work/llama_slugs.txt && python -I fetch.py tbills
python -I prepare.py listings && python -I prepare.py checks && python -I prepare.py nullplan
python -I fetch.py nullperps <scratch>/work/nullplan.json
python -I study.py --load
python -I study.py --period fit && python -I study.py --freeze && python -I study.py --period score
python -I study.py --paths && python -I context.py && python -I report.py
```
