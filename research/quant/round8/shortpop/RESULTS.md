# Shorting after an Upbit or Coinbase listing: results (Dec 1, 2026)

## The answer

1. **No. None of the 5 tests passed.** Shorting the coin's Binance perpetual at the close of the day after an Upbit
   or Coinbase listing announcement, at 1x, for 7 days made **+1.1% a trade** on average (151 shorts, Dec 2023 -
   Oct 2026). Chance that this is luck: P = 0.35 (the bar was 0.01).
2. **Upbit alone did a little better, not enough.** +2.6% a trade (132 shorts). Shorting random older coins on the
   same days lost 1.1%, so the newly listed coins did lag other coins. But the gain over T-bills was not sure
   enough (P 0.13). Coinbase: -9.7% a trade, and only 19 shorts (too few to judge).
3. **The pop is real; the slide is small.** On the announcement day the coin jumped +18% on average (half rose more
   than 7%). From the day-2 close it then fell only 2-4% in a week and 13% (median) in a month. Shortnew's new
   Binance coins fell 16% (median) in a week. Coins that had popped 20%+ made +6.1% a short (32 shorts, P 0.03):
   close, but a fail.
4. **Wipe-outs:** 2 of 151 week-long shorts lost everything (XLM Nov 2024, MOCA Dec 2024), and 14 of 146 month-long
   shorts (1 in 10), half of them in the late-2024 altcoin rally. Shorts paid 1.3% of their size in funding a week on
   average. By year: 2024 lost 10% a trade, 2025 and 2026 made 5-6%.
5. **Money:** $2,000 with 10% put in each short became **$2,235** (worst fall -43%), less than T-bills ($2,275),
   BTC ($4,113) or staked SOL (about $3,715). All of it in each short: **$0** at the first wipe-out.

**What it means for the owner.** This was the independent check of shortnew's thin pass (short a brand-new Binance
listing on day 2). On a different set of listings, the coins that Upbit and Coinbase add, the same short does not
make money reliably. Most of these coins had already traded for months, and shorting them made almost nothing
(+0.6% a trade); the few brand-new tokens among them did better (+4.1%, 22 shorts). So the "pop, then slide" looks
like a new-token effect (likely fresh supply hitting the market), not a general rule about listings, and shortnew's
pass now rests on Binance's own new listings alone. It weakens shortnew's result: treat it as a possible fluke
until a paper test says otherwise.

**Next action for you: none.**

## How it was done

- **Plan first.** `PLAN.md` was committed (01c780d) before any price was downloaded: question, data, filters,
  the 5 tests, nulls, time split and bar. Later changes are in its Amendments table (all made before the scored
  run). Nothing was fitted: every choice copies shortnew or was fixed in the plan.
- **Events.** Round 7's list of listing announcements (`research/quant/round7/listings/events.csv`): Upbit notices
  (a coin added to the KRW, BTC or USDT market; time = when a fast public news feed had the notice, about 1.4 s
  after Upbit) and Coinbase posts ("launching on Coinbase Pro", "Coinbase Roadmap: X Added"; the feed's Coinbase
  source stops in June 2025). Scored: announced Dec 1, 2023 - Oct 16, 2026. Context: Jul 2020 - Nov 2023.
- **The trade (shortnew's, unchanged).** Short the coin's Binance USD-M perpetual at the close of the day after the
  announcement (00:00 UTC two days after the announcement day), 1x, isolated margin, cover 7 (or 30) days later.
  Funding paid or received at every settlement. **Wipe-out** when a day's high reaches about 1.9x the entry (5%
  maintenance margin): the short loses 100% of its margin. Costs: 0.05% fee a side plus slippage by volume
  (0.02-0.25%), doubled in a perp's first 7 days. shortnew's `engine.py` is copied byte for byte.
- **Filters, in order** (counts in the table below):
  - **blinding:** no event on or after Oct 17, 2026; no pump.fun token (MOODENG, PUMP, FARTCOIN, and CAP as
    uncertain; decided from CoinGecko's coin list before any price was downloaded);
  - **ticker identity:** 2 events whose ticker is another coin on Binance (Coinbase's "Popcat (SOL)", Upbit's Gensyn
    "AI") are out;
  - **a perp trading at entry:** a close on the entry day and a perp that already traded on the announcement day;
    the perp's price within 10% of Binance spot where a spot pair exists (2 fails: RAD, RAY);
  - **independent of shortnew:** a coin that was also a new Binance spot listing within about 2 months (so a
    shortnew short of the same coin could overlap) is left out of the tests (55 scored events) and kept for a
    context run ("all events");
  - **one short per coin at a time:** a second event of the same coin within 30 days is dropped.
- **The 5 frozen tests (k = 5, all 1x):** (1) Upbit, 7 days; (2) Coinbase, 7 days; (3) both, 7 days; (4) only
  coins up 20%+ from the close before the announcement to the entry, 7 days; (5) both, 30 days.
- **Nulls.** (a) shortnew's random shorts: each month 10 random established perps (12+ months old; no stablecoins,
  indexes or pump.fun tokens), shorted with the same rule on the same days; the draws are identical to shortnew's in
  all 49 months both studies share. The event's own coin is left out of its null (2 times). (b) T-bills.
- **The bar (shortnew's).** All of: mean per trade minus T-bills > 0 with P < 0.01; beats the random shorts with
  P < 0.01 **and** fewer than 1% of 10,000 random paths as good (the uncentred position); 30+ trades; wipe-outs at
  -100%. P from a block bootstrap over announcement months (10,000 draws).
- **Run.** The scored period was run once (Dec 1, ~02:55 UTC), after the entry table, null draws and code were
  committed (e3ddafa, 6896636).

### Events: what each rule removed

| Exchange | Period | Events | On/after Oct 17 | pump.fun | Other coin | No Binance perp | Perp not trading at entry | Price check | Shared with shortnew | Same coin within 30 d | **Tested** |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Upbit | scored | 250 | 0 | 3 | 1 | 37 | 19 | 2 | 51 | 5 | **132** |
| Coinbase | scored | 58 | 0 | 3 | 1 | 14 | 16 | 0 | 4 | 1 | **19** |
| Upbit | after Oct 16, 2026 | 10 | 10 | - | - | - | - | - | - | - | 0 |
| Upbit | context 2020-23 | 116 | 0 | 0 | 0 | 41 | 30 | 0 | 8 | 0 | **37** |
| Coinbase | context 2020-23 | 115 | 0 | 0 | 0 | 45 | 40 | 0 | 4 | 0 | **26** |

Upbit + Coinbase together (test 3): 151 scored events. Only 22 of them had a perp under 30 days old at entry (a
brand-new token); the rest had traded for months or years.
Shortnew's events were all brand-new tokens.

## Results

### The five frozen tests (scored events, Dec 2023 - Oct 2026)

| Test | Shorts | Mean a trade | Median | Won | Wiped out | Random old coins | P vs T-bills | P vs random | Random paths as good | Pass? |
|---|---|---|---|---|---|---|---|---|---|---|
| 1. Upbit, 7 days | 132 | +2.6% | +5.0% | 61% | 2 | -1.1% | 0.13 | 0.0034 | 0.0000 | no |
| 2. Coinbase, 7 days | 19 | -9.7% | -9.8% | 26% | 0 | -7.1% | 0.98 | 0.65 | 0.78 | too few |
| 3. Both, 7 days | 151 | +1.1% | +3.7% | 57% | 2 | -1.9% | 0.35 | 0.069 | 0.0002 | no |
| 4. Popped 20%+, 7 days | 32 | +6.1% | +10.7% | 72% | 0 | +1.0% | 0.029 | 0.059 | 0.0001 | no |
| 5. Both, 30 days | 146 | +0.2% | +9.9% | 62% | 14 | -3.4% | 0.53 | 0.15 | 0.029 | no |

Returns are on the margin, after fees, slippage and funding. "Random old coins": the same short on random
established coins on the same days (negative = those coins rose). "Random paths as good": the share of 10,000
random-coin paths whose average was at least the rule's. Test 1 beat the random shorts clearly but not T-bills: the
listed coins fell behind other coins, yet in absolute terms the short barely made money.

**Context years (Jul 2020 - Nov 2023, not scored):** Upbit 7 days +4.4% (37 shorts, P 0.14, 0 wiped out);
Coinbase -11.4% (26, 5 wiped out in 2020-21's bull market: BAND, ANKR, STORJ, RLC, GALA); both -2.1% (63, P 0.68);
popped 20%+ -16.5% (20); both 30 days -3.9% (63, 11 wiped out). No better than the scored years.

**Context options (named in the plan, never part of the verdict; all in `TABLES.md`):**
- **All events, including the 55 shared with shortnew:** Upbit 7 days +3.9% (181 shorts, P 0.0135), both 7 days
  +2.8% (204, P 0.058). Better than the independent set: the shared new-token coins carried part of it.
- **New tokens (perp under 30 days old) vs older coins:** +4.1% (22 shorts) vs +0.6% (129).
- **By year (test 3):** 2024 -10.4% a trade (41 shorts; the 14 shorts from Nov 2024, 11 of them announced on Nov
  13, lost 11.8% on average in the post-election rally), 2025 +5.4% (66), 2026 +6.1% (43).
- 2x: +0.8% a trade, 13 of 151 wiped out. No funding: +2.3%. Double costs: +0.8%. A day later: +1.0%. Wipe-out at
  ~1.8x (10% maintenance margin): +0.7%.
- Two subsets looked good: Upbit's KRW-market listings (+5.0% a trade, 94 shorts, P 0.003) and coins that popped
  30%+ (+10.4%, 22 shorts, P 0.001). They are 2 of about 30 context options, and both lost money in
  2020-23 (KRW -3.5%, 19 shorts; 30%+ pop -11.5%, 9 shorts). Not evidence; noted so no one rediscovers them as new.

### The average path after the announcement (scored, test 3's 137 events with a close before the announcement)

| | Day of the announcement | Entry (day 2 close) | Entry + 3 days | Entry + 7 | Entry + 14 | Entry + 30 | Entry + 60 |
|---|---|---|---|---|---|---|---|
| Mean, from the close before the announcement | +17.7% | +13.9% | +11.6% | +9.7% | +13.2% | +8.0% | -0.2% |
| Median, from the close before | +7.1% | +5.5% | +6.0% | +4.2% | +1.8% | +1.6% | -12.8% |
| Mean, from the entry | | 0 | -2.5% | -1.9% | +1.1% | -2.8% | -10.1% |
| Median, from the entry | | 0 | -3.2% | -3.5% | -5.8% | -12.9% | -21.1% |
| Below the entry | | | 62% | 58% | 61% | 65% | 70% |

Perp closes; paths stop at Oct 31, 2026 (131 events reach 30 days, 128 reach 60). For comparison, shortnew's new
Binance listings from their day-2 close: -10.1% mean and -16.2% median after 7 days, -31% median after a month.
Including the shared coins (174 events), the slide is a bit steeper (-3.5% mean, -4.8% median at 7 days; -18%
median at 30 days). Context years: +3.2% mean, -2.5% median at 7 days.

### Every wipe-out (scored)

- **7-day shorts (tests 1 and 3):** XLM (Upbit, announced Nov 13, 2024, short at the Nov 14 close, wiped out Nov 18
  at 1.95x) and MOCA (Upbit, Dec 16, 2024; short Dec 17; wiped out Dec 20 at 2.05x). Tests 2 and 4: none.
- **30-day shorts (test 5), 14 of 146:** ASTR (Upbit Dec 18, 2023), BIGTIME (Sep 5, 2024), BONK (Oct 22, 2024),
  EGLD, FIL, OXT and XLM (all Upbit Nov 13, 2024), JASMY (Nov 20, 2024), MOCA (Dec 16, 2024), ENA (Jul 11, 2025),
  IN (Sep 24, 2025), TRUST (Nov 5, 2025), SLX (Jun 1, 2026), PROM (Aug 12, 2026). Peaks 1.92-2.13x the entry.
- Worst 7-day squeezes that survived: RVN (Jun 2025, 1.86x, -50%), MOG (Coinbase Dec 2024, -39%), GTC (Oct 2026,
  -51%), TURBO (Coinbase Dec 2024, -40%). Full list with funding in `TABLES.md`.

### Funding paid by shorts

7-day shorts (test 3): mean -1.3% of the position (paid), median about 0; half paid on balance; worst -11.3% in
one week (BIRB, Feb 2026). 30-day shorts: mean -2.6%, worst -36% (ORCA, Mar 2025). Without funding, test 3 would have
made +2.3% a trade instead of +1.1%.

### Trades a month and $2,000

- **Trades:** test 3 about 4.3 a month (151 in 35 months); Upbit 3.8; Coinbase 0.5; the pop subset 0.9.
- **All-in, one short at a time:** tests 1, 3 and 5 end at **$0** (a wipe-out). Test 4: $14,452 from 23 shorts
  (no wipe-out came; luck, and it failed the bar). Test 2: $454.
- **10% of the account per short** (fixed in the plan; shorts may overlap): test 1 **$2,725** (worst fall -33%),
  test 3 **$2,235** (-43%), test 4 $2,420 (-5%), test 5 $2,028 (-61%), test 2 $1,657. 20% per short on test 3:
  $3,207 (-56%).

## Compared with the other options (Dec 1, 2023 - Oct 31, 2026, $2,000)

| Option | $2,000 becomes | Note |
|---|---|---|
| Test 3, 10% per short | $2,235 | worst fall -43% |
| Test 1 (Upbit only), 10% per short | $2,725 | worst fall -33%; failed the bar |
| Any test, all money in each short | $0 | first wipe-out (except test 4) |
| shortnew's rule 1, 10% per short | $5,665 | worst fall -29% (its own study) |
| Hold BTC | $4,113 | |
| Hold SOL | $3,222 | about $3,715 with ~5% a year staking |
| T-bills | $2,275 | |
| The memecoin rule | loses about 5% a trade | |

## Does this support or weaken shortnew's result?

**It weakens it.** shortnew found +7.2% a trade (P 0.0085) shorting brand-new Binance listings on day 2. Here the
same short on a different set of listings made +1.1% (P 0.35), or +2.6% on Upbit's alone (P 0.13). The coins did
pop on the announcement and drift lower afterwards, but much less than new Binance tokens, and shorts paid funding.
What did replicate: the listed coins lagged random established coins (test 1, P 0.0034), and the few brand-new
tokens in this set behaved like shortnew's (+4.1% a trade, 22 shorts). So whatever shortnew caught is specific to
new tokens on Binance, a narrower claim with only one sample behind it. If the owner ever runs shortnew's paper
test, it should be read with this in mind: expect less, and stop early on the planned loss limit.

## What it would take in practice ($700-$2,000, no country assumed)

Nothing passed, so nothing is proposed. For the record: it would need a Binance account with USD-M futures (identity
checks; futures are closed in some countries), USDT on the exchange, about 4 shorts a month opened at 00:00 UTC two
days after each Upbit or Coinbase announcement, and the risks of any short: a price can double in days (1 short in
75 here over a week, 1 in 10 over a month) and the whole margin of that short is lost; funding charges; exchange
risk; taxes where you live.

## Honesty: variants, and what was seen when

- **5 frozen tests**, k = 5, bar P < 0.01. About 30 context options a period (named in the plan's section 8,
  computed in the same run, never part of the verdict) are all in `TABLES.md`, including the two that look good.
- **Known before the plan (01c780d, Dec 1 ~01:10 UTC):** shortnew's results (new Binance listings slid after day 2
  in these years), round 6's spot result, and round 7's first-hour moves after Upbit/Coinbase announcements (Upbit
  about +24% in 5 minutes on average). Not known: anything past the announcement day for these events.
- **After the plan, before any price:** blinding and identity decisions (CAP, Popcat-as-SOL, Gensyn-as-AI),
  committed with the event table and code (2407415).
- **After prices up to each entry, before any return:** the entry table, pop flags and null draws (e3ddafa).
- **A code dry run on the context years** while the null coins were still downloading (its context results were
  seen; nothing changed). **The machine restarted at ~02:17 UTC** mid-download; files were checked and the
  download resumed (Amendments). **Scored run once** at ~02:55 UTC; then paths, benchmarks and this report.
- No setting changed after scoring.

## Limits

- **Event times and coverage.** Upbit's time is a public feed's (about 1.4 s after Upbit); the feed missed some
  2024-26 Upbit listings (11 filled from a third-party table by round 7). Coinbase's times are unverified and its
  source stops in June 2025, so Coinbase has only 19 scored shorts.
- **Many Upbit events are not new listings at all:** a coin already on Upbit getting a BTC or USDT market (e.g. the
  Nov 13, 2024 notice adding 12 coins to Upbit's USDT market). They are in round 7's list and were kept as planned;
  the KRW-market split is in the context options.
- **Identity by ticker.** 53 scored events had no Binance spot pair to check the perp against; names were checked
  by hand before any price (`blinding.json`).
- **Daily candles** (a wipe-out is judged on the day's last-trade high, which wicks above Binance's mark price:
  conservative); the 5% maintenance margin is assumed; slippage is a volume model, not an order book.
- **Funding data ends Oct 31, 2026**, so 5 late events have no 30-day trade.
- **The null** uses 10 random established perps a month; for test 3, 18 of 1,510 null coin-trades are empty (2 the
  event's own coin, left out as planned; 16 missing data, e.g. months Binance never published for EOS, FRONT, SRM).
- **3 scored years**, with one sharp altcoin rally (Nov 2024) that hit many Upbit shorts at once.

## Sources

- Events: `research/quant/round7/listings/events.csv` (built there from https://news.treeofalpha.com/api/history,
  Upbit and Coinbase sources, and https://github.com/pianist161/crypto-exchange-listings for 11 Upbit gaps).
- Binance USD-M perpetual daily klines and funding: https://data.binance.vision (`data/futures/um/monthly/`), file
  lists from https://s3-ap-northeast-1.amazonaws.com/data.binance.vision
- Binance spot daily klines: https://data-api.binance.vision/api/v3/klines
- US T-bills: https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2026/all?type=daily_treasury_bill_rates&field_tdr_date_value=2026&page&_format=csv
- Blinding check: https://api.coingecko.com/api/v3/coins/list?include_platform=true
- Reused: `research/quant/round8/shortnew/` (engine, costs, null procedure, blinding lists, listing dates).

## Files and rerun

In `research/quant/round8/shortpop/`: `PLAN.md` (plan and amendments), `RESULTS.md` (this), `TABLES.md` (every
table, both periods), `blinding.json`, `events_base.csv` (every Upbit/Coinbase event and why it was kept or not),
`events_entry.csv` (entry checks, pop flags, sets), `null_draws.json`, `results_scored.json`,
`results_context.json`, `trades_score.csv`, `trades_context.csv`, `paths.json`; scripts `common.py`, `engine.py`
(shortnew's), `fetch.py`, `blinding.py`, `events.py`, `prepare.py`, `study.py`, `report.py`, `selftest.py`.

Rerun (Python with `-I`; downloads go to `R8SP_SCRATCH`, default the scratchpad's `r8shortpop/`; about 1.5 hours of
downloads at about one request a second, a minute of computing):

```
python -I selftest.py
python -I fetch.py gecko && python -I fetch.py meta && python -I fetch.py tbills
python -I blinding.py                      # candidates; decisions are in blinding.json
python -I events.py && python -I prepare.py perpplan
python -I fetch.py zips <scratch>/work/perpplan.json um_event && python -I fetch.py spot <scratch>/work/spot_symbols.txt
python -I prepare.py entry && python -I prepare.py nullplan
python -I fetch.py zips <scratch>/work/nullplan.json um_null
python -I study.py --load && python -I study.py --period context && python -I study.py --period score
python -I study.py --paths && python -I report.py
```
