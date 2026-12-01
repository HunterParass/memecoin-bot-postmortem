# Shorting brand-new perp listings on other exchanges: results (Dec 1, 2026)

## The answer

1. **No. The rule did not work on other exchanges.** I used shortnew's exact short (short at the close of day 2,
   1x, cover 7 days later). On 71 brand-new perp listings on OKX and Hyperliquid, for coins Binance had not
   listed, it **lost 4.2% a trade** (Jan 2023 - Oct 2026). Shorting random older coins on the same days lost 1.5%.
   None of the 3 tests passed. The luck test read P = 0.77, and the bar was 0.0167.
2. **Wipe-outs came twice as often.** 8 of 71 shorts (about 1 in 9) lost their whole stake when the coin doubled
   or more within the week. PANDORA went to 4.5x in Feb 2024. In shortnew it was about 1 in 19. Most shorts still
   won (62%, half made more than +5.7%), but the wipe-outs ate all of it.
3. **The two exchanges differed.** OKX alone made **+3.2% a trade** (49 shorts), but that could easily be luck
   (P 0.26). Hyperliquid lost **20.6% a trade** (22 shorts): in 2023 it listed thin memecoins (HPOS, RLB, UNIBOT,
   OX) that shot up. Adding the coins Binance also listed gives 252 shorts at -2.2% a trade.
4. **Money:** $2,000 with 10% put in each short became **$1,401** (at worst 44% down). Putting all of it in each
   short: **$0**. Over the same time (Jan 2023 - Nov 2026), T-bills made $2,394, BTC $7,207 and SOL $14,558
   (about $17,600 staked).
5. **Typical new coins did slide, just not reliably.** A week after the day-2 close the typical coin was 5.7%
   lower. On shortnew's Binance coins it was 16% lower. But a few coins doubled or tripled, so on average the
   coins went **up 29%**. Bybit could not be tested: it blocks this network.

**What it means for the owner.** This was the fastest independent check of shortnew, the only short-selling lead
left. It weakens it: the same rule on a fresh set of brand-new tokens lost money, and wiped out twice as often.
shortpop had already found nothing on Upbit and Coinbase listings. So shortnew's pass now looks like a Binance-only
quirk or luck, not a rule you can carry anywhere. Don't put money on it. If a paper test ever runs, expect about
zero.

**Next action for you: none.**

## How it was done

- **Plan first.** `PLAN.md` was committed (270815a) before any price was read. It fixed the question, data, event
  rules, filters, costs, the 3 tests, the nulls and the bar. Later changes are in its Amendments table. All but
  the last two were made before any return was computed.
- **Venues.** OKX and Hyperliquid. **Bybit is dropped**: its API answers 403 ("CloudFront ... block access from
  your country") here, and nothing was done to get around it.
- **Events.** A listing is a USDT perp's first trading day P on OKX (from OKX's daily all-swap funding files,
  2022-01-17 on, which include swaps delisted since) or on Hyperliquid (its perp list, live and delisted).
  - **One event per token, at its earliest venue.** The same ticker on both venues counts as one token if their
    closes on a common day agree within 10%.
  - **Blinding.** No pump.fun tokens at all: 48 candidates out, decided by name before any price
    (`blinding.json`). No listing on or after Oct 17, 2026. Tickers holding an AI model's or lab's name were
    filtered by script (6 OKX swaps).
  - **Not new.** Hyperliquid's launch set (54 assets) and OKX swaps already trading in Jan 2022 were left out.
- **Independence from Binance.** For each token, its first Binance spot or USD-M day B, from data.binance.vision.
  The same ticker on Binance counts as the same token if its USD price agrees within 10%.
  - B more than 60 days before P: an **old Binance coin** (68 tokens), out of every test.
  - B within 60 days either side: **overlap** (181), used only in test 3.
  - No Binance listing, or B more than 60 days after P: **independent** (71: 49 OKX, 22 Hyperliquid).
- **The trade (shortnew's rule 1, unchanged; its `engine.py` copied byte for byte).** Short at the close of
  P + 1 (00:00 UTC two days after the first day), 1x isolated margin, cover at the close 7 days later.
  - Funding is paid or received at every settlement: OKX every 8, 4, 2 or 1 hours; Hyperliquid every hour.
  - **Wipe-out** when a day's high reaches about 1.9x the entry (shortnew's 5% maintenance margin). Test 2 used each
    venue's own margin instead.
  - Costs: the venue's taker fee (OKX 0.05%, Hyperliquid 0.045%) plus shortnew's slippage by volume, doubled in a
    perp's first week.
- **The 3 frozen tests (k = 3, bar P < 0.0167):** (1) independent tokens, both venues pooled; (2) the same with each
  venue's own maintenance margin; (3) independent plus overlap tokens (shares coins with shortnew, so context for
  the shortnew question).
- **Nulls.** (a) Each month, 10 random established perps **of the same venue** (on it for 12+ months, or 30+ days
  if Binance has had their perp for 12+ months), shorted with the same rule on the same days. (b) T-bills.
- **The bar.** All of these must hold:
  - mean minus T-bills > 0 (P < 0.0167);
  - beats the random shorts (P < 0.0167), and fewer than 1.67% of 10,000 random paths do as well;
  - a **portfolio-level check** (the holds overlap): the 10%-a-short account must beat T-bills month by month (3-month
    block bootstrap), and fewer than 1.67% of 10,000 random-coin accounts may end as high;
  - 30+ trades.
  P values come from a block bootstrap over listing months (10,000 draws).

### Listings: what each rule removed

| | OKX | Hyperliquid |
|---|---|---|
| USDT perps seen (2022-2026) | 711 | 235 |
| not a coin (stocks, pre-IPO, commodities, stablecoins, test swaps) / name filter | 264 / 6 | 3 / 0 |
| already trading when the data start (old) / Hyperliquid launch set | 119 | 54 |
| listed on or after Oct 17, 2026 | 2 (+1 found later) | 1 |
| pump.fun or uncertain (never downloaded) | 34 | 14 |
| delisted with no candles at OKX | 16 | 0 |
| **tokens, scored years (2023 - Oct 16, 2026), at their earliest venue** | **203** | **117** |
| - old Binance coins (out) | 42 | 26 |
| - overlap with Binance (test 3 only) | 112 | 69 |
| - **independent (tests 1-2)** | **49** | **22** |
| tokens, 2022 (context) | 9 | 0 |

## Results

### The three frozen tests (scored: listings Jan 2023 - Oct 16, 2026)

| Test | Shorts | Mean a trade | Median | Won | Wiped out | Random same-venue coins | P vs T-bills | P vs random | Random paths as good | 10% account ($2,000) | Pass? |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1. Independent, 7 days | 71 | **-4.2%** | +5.7% | 62% | 8 | -1.5% | 0.77 | 0.70 | 0.96 | $1,401 (worst -44%) | **no** |
| 2. Same, venue's own margin | 71 | -4.2% | +5.7% | 62% | 8 | -1.4% | 0.77 | 0.70 | 0.96 | $1,401 (worst -44%) | **no** |
| 3. Including Binance-listed tokens | 252 | -2.2% | +9.5% | 64% | 31 | +0.4% | 0.70 | 0.75 | 1.00 | $780 (worst -76%) | **no** |

Returns are on the margin, after fees, slippage and funding. "Random paths as good" is the share of 10,000 random
same-venue paths at least as good: the uncentred position, where small means good. The portfolio check also fails
everywhere: account vs T-bills P 0.87, 0.87 and 0.74; random-coin accounts as good 0.98, 0.98 and 1.00.

- **Test 2 equals test 1.** OKX's maintenance margin for small positions is lower (median 1.25%, wipe-out near
  1.97x) and Hyperliquid's higher (1/(2 x max leverage): 10-17% for most new coins, near 1.71-1.82x). But no trade
  peaked in between: every wipe-out went past 2x.
- **2022 (context):** only 9 OKX tokens (2 independent): too few to say anything (`TABLES.md`).

### By venue and by year (test 1; context, never part of the verdict)

| Slice | Shorts | Mean a trade | Median | Wiped out | Random coins | P vs T-bills |
|---|---|---|---|---|---|---|
| OKX | 49 | +3.2% | +6.1% | 2 | -2.1% | 0.26 |
| Hyperliquid | 22 | -20.6% | -1.5% | 6 | -0.0% | 0.93 |
| 2023 | 22 | -18.4% | -1.8% | 5 | -3.4% | 0.93 |
| 2024 | 30 | -0.7% | +6.0% | 2 | -0.3% | 0.55 |
| 2025 | 9 | +13.1% | +29.8% | 1 | +4.0% | 0.20 |
| 2026 (to Oct 16) | 10 | +1.1% | +9.3% | 0 | -5.6% | 0.47 |

Test 3 (252 shorts): OKX +4.8% (161, P 0.09), Hyperliquid -14.7% (91); 2023 -14.9%, 2024 -6.5%, 2025 +7.2%,
2026 -1.9%. Old Binance coins newly listed on these venues: -11.1% (68).

The only part that looks like shortnew is OKX in 2025. shortnew also had its best year in 2025 (+10.7% a trade).
That is one good year in one slice, picked out after the fact.

### Other settings (context; all in `TABLES.md`)

| Setting (test 1) | Mean a trade | Wiped out |
|---|---|---|
| as frozen | -4.2% | 8 |
| held 30 days | +0.0% | 12 |
| 2x leverage | -4.8% | 16 |
| no funding | -4.4% | 8 |
| double costs | -4.6% | 8 |
| entered a day later | -8.2% | 9 |
| 10% maintenance margin (~1.8x) | -5.3% | 10 |

No setting gets close to a pass.

### The average price path from the day-2 close (perp closes on the event venue)

| Set | Events | +1 day | +3 days | +7 days | +14 days | +30 days | Below the entry at +7 / +30 |
|---|---|---|---|---|---|---|---|
| Independent: mean | 71 | +1.2% | +12.7% | +28.8% | +18.0% | +30.0% | |
| Independent: median | 71 | -2.0% | -2.1% | -5.7% | -2.9% | -11.7% | 61% / 61% |
| With Binance-listed: mean | 252 | -1.2% | +1.3% | +6.7% | +3.2% | +4.9% | |
| With Binance-listed: median | 252 | -3.1% | -6.7% | -11.6% | -12.3% | -24.3% | 65% / 69% |
| shortnew's Binance listings: median (its study) | 170 | -1.7% | | -16.2% | -20.6% | -31.4% | 76% / 78% |

Most coins drift down, as on Binance, but less. And the right tail is much fatter: the mean is pulled far up by a
few coins that doubled or more. A short pays for every one of those in full.

### Every wipe-out (test 1)

| Coin | Venue | Short at the close of | Peak / entry |
|---|---|---|---|
| HPOS | Hyperliquid | May 11, 2023 | 3.97x |
| OX | Hyperliquid | May 31, 2023 | 2.62x |
| UNIBOT | Hyperliquid | Jun 15, 2023 | 2.26x |
| RLB | Hyperliquid | Jun 29, 2023 | 3.49x |
| SHIA | Hyperliquid | Aug 23, 2023 | 2.06x |
| PANDORA | Hyperliquid | Feb 3, 2024 | 4.48x |
| MEMEFI | OKX | Nov 23, 2024 | 2.32x |
| PI | OKX | Feb 21, 2025 | 2.44x |

Near misses that survived: RACA (OKX, Oct 2023, 1.86x, -40%), CNPY (OKX, Sep 2026, 1.76x, -83% with 9.8% funding
paid). Test 3 had 31 wipe-outs in 252 (1 in 8), including IP (4.7x, Feb 2025), JUP (3.9x, Dec 2023) and XPL
(3.3x, Aug 2025). The full list is in `TABLES.md`.

### Funding paid by shorts

- **Test 1:** the average short **received** 0.25% of its size (median +0.37%); 30% paid on balance. The worst paid
  10.8% in a week (PIGGY, OKX, Oct 2025).
- **Test 3:** the average short paid 0.5%, and the worst paid 44% in a week (COAI, OKX, Oct 2025).
- Hyperliquid's funding history only starts in mid-May 2023. 39 earlier Hyperliquid trades (4 in test 1) are
  counted with zero funding.

### Trades a month and $2,000

- About **1.5 shorts a month** in test 1 (71 in 46 months; none in 21 of them), 5.5 in test 3.
- **Test 1, 10% of the account per short** (shortnew's sizing; shorts may overlap): **$1,401**, worst fall -44%.
  At 5%: $1,699 (-24%). At 20%: $866 (-70%).
- **All-in, one short at a time:** **$0** in every test (the first wipe-out ends it).
- Test 3 at 10%: $780 (-76%).

## Compared with the other options

| Option | $2,000 becomes | Note |
|---|---|---|
| This rule, test 1, 10% per short | $1,401 | Jan 2023 - Nov 2026; worst fall -44% |
| This rule, all in each short | $0 | first wipe-out |
| T-bills | $2,394 | Jan 1, 2023 - Nov 30, 2026 |
| Hold BTC | $7,207 | same span |
| Hold SOL | $14,558 | about $17,600 with ~5% a year staking |
| shortnew's rule 1 on Binance (its study) | $5,665 | Dec 2023 - Oct 2026, 10% per short; +7.2% a trade, 168 shorts |
| The memecoin rule | loses about 5% a trade | |

## Does this support or weaken shortnew?

**It weakens it.** shortnew found +7.2% a trade (P 0.0085; about +6% and P 0.016 with ACT and PNUT priced).
Here, the same frozen rule on 71 brand-new tokens on OKX and Hyperliquid made -4.2% a trade (P 0.77), with twice
the wipe-out rate. On 252 shorts including the tokens Binance also listed, it made -2.2%. The direction partly
replicated: most coins slid, and OKX alone made +3.2%. But the size did not, and nothing beat the random-coin
shorts. Together with shortpop (Upbit/Coinbase listings: +1.1%, P 0.35), two independent checks have now failed.
So shortnew's pass looks like either a fluke among hundreds of tests or something specific to Binance's own
listings. Nothing here suggests a faster paper test; no paper test is proposed.

## What it would take in practice ($700-$2,000, no country assumed)

Nothing passed, so nothing is proposed. For the record:
- OKX needs an account with identity checks; OKX perps are closed to residents of some countries.
- Hyperliquid needs a self-custody wallet and USDC moved onto its chain; its front end is blocked in some
  countries, and you carry smart-contract and bridge risk.
- About 1-2 new listings a month; each short at 00:00 UTC two days after the first trading day.
- Expect 1 short in 9 lost completely, often within days.

## Honesty: variants, and what was seen when

- **3 frozen tests**, k = 3, bar P < 0.0167, plus a portfolio-level check fixed in the plan. About 27 context
  options a period were computed in the same run and are all in `TABLES.md`. None comes close to a pass; OKX 2025
  is the best-looking slice.
- **Known before the plan (270815a, Dec 1 ~03:30 UTC):** shortnew's results, paths and wipe-outs; shortpop's;
  leads_sens's and the review's; venue metadata (tickers, list times, max leverage). No price.
- **After the plan, before any price:**
  - blinding decisions (`blinding.json`) and the OKX/Hyperliquid universe (`universe.csv`), from names, list
    times and funding-file dates (66e81c5);
  - Binance first days, from file names and first candles.
- **Before any return:** the event table (`events.csv`) and the null draws (`null_draws.json`), committed in
  b86fe01. To build them, only dates and the closes on identity-check days were read; the downloaded candle
  windows were not looked at.
- **Before scoring:** data checks and amendments (87a5ff7).
- **Scored run once** (Dec 1, ~04:58 UTC). Then the 2022 context run found a T-bill bug that touched only 2022
  months. After the fix the scored output was regenerated and is byte-identical.
- **One fix after scoring, to the null only.** A file scan found that one OKX swap whose ticker holds a filtered
  name had slipped into the random-coin pool: a lookup missed it because its row is withheld. It was drawn in 3
  months. It is now dropped from those draws; the other draws keep their seeds and are unchanged. The rule's own
  trades did not change.
  - The random-coin mean moved by under 0.1 point.
  - P vs random moved from 0.696 to 0.699 in test 1, and from 0.746 to 0.752 in test 3.
  - No verdict changed, and no rule setting changed after scoring.
- **Blinding.** No pump.fun token was priced. 2 listings dated on or after Oct 17, 2026 (XTEN on Hyperliquid, JCT
  on OKX) had candles downloaded; only their dates were read, and they are not used. They are not pump.fun coins
  and not BOOST-rule outcomes, so nothing goes in the exposure log. Nothing about the owner's bot was opened.

## Limits

- **Only two venues.** Bybit was blocked. Gate, Bitget and MEXC often list earlier and were not in the brief.
- **"Brand-new" means new to perps on these venues, not always a new token.** Most are launch-day tokens, but
  some independent events are older tokens getting their first perp here. Examples:
  - TON on Hyperliquid in Oct 2023, OKB on OKX in Sep 2025;
  - pre-launch perps on Hyperliquid (EIGEN in Apr 2024, ZRO in Sep 2023, MEGA in Oct 2025).
  The OKX pre-market split found no flagged swaps among these events.
- **Survivorship.** 16 delisted OKX swaps have no candles at OKX and are missing. Delisted coins usually fell,
  which would have helped a short, so the OKX result may be slightly too low. Hyperliquid's delisted assets are
  all included.
- **Wipe-outs use last-trade daily highs.** The exchanges use a mark price, which wicks less. On thin Hyperliquid
  memecoins in 2023 this may count a few wipe-outs that a mark price would not have. But the moves were large
  (2-4.5x) and mostly real manias (UNIBOT, RLB, PANDORA).
- **Funding:** Hyperliquid has none before mid-May 2023 (39 trades counted at zero). 134 unreadable OKX rows were
  dropped.
- **Maintenance margins are today's values**, not those at listing. Test 2 showed it did not matter here.
- **Slippage is shortnew's volume model.** Hyperliquid's quote volume is estimated as base volume x the day's
  typical price.
- **The independent set is small** (71 shorts, 1.5 a month) and concentrated: Hyperliquid 2023 drives most of the
  loss. OKX alone, +3.2% on 49 shorts, cannot be told apart from zero (P 0.26) or from shortnew's +6-7%.

## Sources

- OKX swap list: https://www.okx.com/api/v5/public/instruments?instType=SWAP
- OKX daily candles: https://www.okx.com/api/v5/market/history-candles?instId=BTC-USDT-SWAP&bar=1Dutc
- OKX historical files (funding, 1-minute candles): https://www.okx.com/api/v5/public/market-data-history (files on
  https://static.okx.com/cdn/okex/traderecords/)
- OKX position tiers: https://www.okx.com/api/v5/public/position-tiers?instType=SWAP&tdMode=isolated&instFamily=BTC-USDT
- OKX fees: https://www.okx.com/fees
- Hyperliquid info API (meta, candleSnapshot, fundingHistory): https://api.hyperliquid.xyz/info
- Hyperliquid fees: https://hyperliquid.gitbook.io/hyperliquid-docs/trading/fees
- Hyperliquid liquidations: https://hyperliquid.gitbook.io/hyperliquid-docs/trading/liquidations
- Bybit (blocked): https://api.bybit.com/v5/market/instruments-info
- Binance listings: https://data.binance.vision (file lists via
  https://s3-ap-northeast-1.amazonaws.com/data.binance.vision) and https://data-api.binance.vision/api/v3/klines
- US T-bills: https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2026/all?type=daily_treasury_bill_rates&field_tdr_date_value=2026&page&_format=csv
- Blinding check: https://api.coingecko.com/api/v3/coins/list?include_platform=true
- Reused: `research/quant/round8/shortnew/` (engine, cost model, null method, blinding list).

## Files and rerun

In `research/quant/round8/shortxv/`:
- `PLAN.md` (plan and amendments), `RESULTS.md` (this), `TABLES.md` (every table).
- `universe.csv` (every OKX and Hyperliquid perp and its status), `blinding.json`, `events.csv` (every token, its
  earliest venue, P, entry, Binance identity notes and set), `events_dropped.csv`.
- `null_draws.json`, `data_checks.json`, `results_scored.json`, `results_context.json`, `trades_score.csv` and
  `trades_context.csv` (every trade with its null), `paths.json`.
- Scripts: `common.py`, `engine.py` (shortnew's, byte for byte), `fetch.py`, `universe.py`, `blinding.py`,
  `lists.py`, `events.py`, `prepare.py`, `study.py`, `report.py`, `selftest.py`.

Rerun (Python with `-I`). Raw downloads go to `R8XV_SCRATCH`, which must be set. Expect about 2.5 hours of
downloads at about one request a second per venue, and a few minutes of computing. Venues serve today's lists,
so a later rerun can differ slightly.

```
export R8XV_SCRATCH=<scratch folder>; P="nice -n 10 python -I"; W=$R8XV_SCRATCH/work
$P selftest.py
$P fetch.py okx_inst && $P fetch.py hl_meta && $P fetch.py gecko && $P fetch.py tbills && $P fetch.py bn_meta
$P fetch.py okx_funding 2022-01-01 2026-11-30
$P universe.py hl && $P universe.py okx            # decisions are in blinding.json (blinding.py lists cases)
$P lists.py hl && $P fetch.py hl_candles $W/hl_coins.txt
$P universe.py binance && $P fetch.py bn_first $W/bn_symbols.txt
$P events.py okxplan && $P fetch.py okx_api $W/okx_api_plan.json && $P fetch.py okx_files $W/okx_files_plan.json
$P events.py okxmore && $P fetch.py okx_files $W/okx_files_plan2.json     # repeat until "0 more files"
$P events.py identity && $P fetch.py okx_api $W/okx_api_plan_id.json && $P fetch.py bn_close $W/bn_close_plan.json
$P events.py build && $P prepare.py nullplan && $P prepare.py tierlist
$P fetch.py okx_api $W/null_okx_api.json && $P fetch.py okx_files $W/null_okx_files.json
$P fetch.py okx_tiers $W/okx_families.txt && $P fetch.py hl_funding $W/hl_funding_plan.json && $P fetch.py bench
$P study.py --load && $P study.py --checks
$P study.py --period score && $P study.py --period context && $P study.py --paths && $P report.py
```
