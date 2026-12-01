# Funding gap between Hyperliquid and Binance (long the perp where funding is lower, short where it is higher): the plan, fixed before any funding rate was read (Dec 1, 2026)

**Question.** For BTC, ETH, SOL and other large perpetuals listed on both Hyperliquid (HL, hourly funding) and
Binance USD-M (BN, 8-hourly funding), how big and how persistent is the funding difference, and does the rule "open
the price-neutral pair when the trailing funding gap exceeds X a year, close when it falls below Y" earn more than
US T-bills on all the money tied up as margin on both venues, after fees on both legs, the cost of moving USDC
between the venues, and the risk of one leg being liquidated in a spike (fixed leverage, intraday highs and lows)?

Written ~01:50-02:30 UTC on Dec 1, 2026, before any funding rate, price or volume value was downloaded or read.
**What had been seen (metadata only, `probe.py`):** HL's `meta` (235 perps, 56 delisted; names, max leverage,
size decimals); HL `fundingHistory` answers keyless, 500 hourly rows a call, and **starts on May 12, 2023 00:00 UTC
for BTC, ETH and SOL** (only the timestamps and field names `coin, fundingRate, premium, time` were printed); HL
`candleSnapshot` 1d answers with candles back to 2020 for BTC and ETH (fields `t,T,o,h,l,c,v,n,i,s`; candles before
HL's 2023 launch are an import, unused here); data.binance.vision lists 1,011 USD-M symbols with funding files,
**funding archived to Oct 2026; no November 2026 monthly or Nov 30 daily file yet**; 209 HL perps (incl. delisted)
have a Binance `<NAME>USDT` funding archive; Deribit lists BTC-PERPETUAL, ETH-PERPETUAL and many USDC-linear
perps. Also read (public docs): HL fees and funding pages, HL bridge page; Binance's futures fee FAQ (search
results). Changes after this commit go in the Amendments table, with the time and whether they were decided before
any of their data was read.

**Known beforehand, not from this data (honesty).** Round 8's carry study (research/quant/round8/carry): BN BTC
funding paid a short ~7% a year in Dec 2022 - Nov 2026, 31% in 2021, ~3% in 2026; on BN, SOL, BNB, ATOM, TRX and
DOT funding averaged negative in 2025 or 2026. Round 4 (research/quant/round4/beyond): a SOL carry on **HL** funding
earned 13.0% then 3.8% a year (Nov 2024 - Nov 2026). Together these suggest HL's SOL funding sat above BN's in the
last year by a few points. General knowledge: both venues add a fixed "interest" of 0.01% per 8 hours (10.95% a
year) when the premium is small, so their funding is often identical and the gap comes from premium differences;
public arbitrage dashboards show bigger cross-venue gaps on small altcoins than on BTC/ETH; HL's own token HYPE
trades on both. I expect small gaps on BTC/ETH (a few points a year, often below costs) and larger, less steady gaps
on altcoins. Nothing about memecoin results, pump.fun trading or the owner's bot is touched.

## 1. Data (public, keyless; about one request a second, slower for HL; User-Agent "research-script")

| What | Source |
|---|---|
| HL hourly funding (`fundingRate` per hour, `premium`) | `POST https://api.hyperliquid.xyz/info {"type":"fundingHistory","coin":C,"startTime":ms}`, paged 500 rows at a time, May 12, 2023 - Nov 30, 2026 |
| HL daily candles (open, high, low, close, base volume, trade count) | `{"type":"candleSnapshot","req":{"coin":C,"interval":"1d",...}}` (UTC days) |
| HL perp list, max leverage, size decimals, delisted flag | `{"type":"meta"}` |
| BN funding settlements (8 h, or 4 h/1 h where the file says) | data.binance.vision `futures/um/monthly/fundingRate/<C>USDT/` (May 2023 - Oct 2026) |
| BN November 2026 funding | rebuilt from the 1-minute premium index (`premiumIndexKlines`, monthly Sep-Oct 2026 for the check, daily Nov 1-29) with Binance's formula, as round 8's carry study did (rule below) |
| BN daily perp candles (high, low, close, quote volume) | `futures/um/monthly/klines/<C>USDT/1d/` + `daily/` for Nov 1-29, 2026 |
| BN mark-price daily candles | `futures/um/monthly/markPriceKlines/...`: **only** for a coin-month where the last-price check flags a BN-leg liquidation (section 4) |
| Deribit BTC-PERPETUAL, ETH-PERPETUAL hourly funding (`interest_1h`) | `deribit.com/api/v2/public/get_funding_rate_history` (description only, section 6) |
| US T-bills | US Treasury daily bill-rate CSV (home.treasury.gov `daily_treasury_bill_rates`, 2023-2026), "13 WEEKS COUPON EQUIVALENT" |
| Comparisons (context, not tests) | DefiLlama `yields.llama.fi/chart/aa70268e-4b52-42bf-a116-608b370f9501` (Aave v3 Ethereum USDC, `apyBase`); Binance spot daily closes for BTC and SOL (`data-api.binance.vision/api/v3/klines`); staked SOL ~5% a year (round 4) |

**The last day is Nov 29, 2026** (BN's archive has nothing later). **HL history starts May 12, 2023** (first full
UTC day under the convention below).

**BN November 2026 funding (rule, as round 8's carry study).** Each BN settlement after the last archived one is
rebuilt from the 1-minute premium index: F = P + clamp(0.01% - P, -0.05%, +0.05%), scaled by N/8 for an N-hour
interval, P = the time-weighted average premium over the interval (weights 1..n). Checked per coin on Sep 1 - Oct 31,
2026 before any return: daily sums must correlate >= 0.95 with the real ones and the median absolute error per
settlement must be <= 0.0005 percentage points. A coin that fails is **not traded after Oct 31, 2026**: any open pair
is closed at the Oct 31 close and its slot stays idle (earns 0) to the end (reported).

**Checks before any return (`checks.json`):** HL settlements per UTC day (24 expected) and hourly gaps; BN
settlements per day and intervals; missing candle days on each venue; days when the HL and BN closes differ by over
2%; the November rebuild check; Deribit coverage; T-bill coverage; HL's modal hourly rate equals 0.00125% (1/8 of the
0.01% interest: confirms the "per hour" units). A coin missing over 5% of the days of a period in which it is used
is dropped from that period (amendment logged).

Raw files go to the scratch folder (one new folder per source), never into the repository; deleted at the end.

## 2. The universe (fixed now; the memecoin exclusion is part of it)

A **shared perp** is an HL perp `NAME` whose Binance USD-M contract is exactly `NAME` + `USDT` (no renaming is
matched: e.g. HL RNDR vs BN RENDERUSDT counts only under the name both use).

**Excluded, decided now from names only (no funding, price or volume read):**
1. **Memecoins:** every HL name with a `k` prefix (kPEPE, kSHIB, kBONK, kFLOKI, kNEIRO, kDOGS, kLUNC) and every
   Binance `1000...`/`1000000...` contract; PUMP itself; every token created on pump.fun; and this fixed list of the
   shared names: **DOGE, SHIB, PEPE, BONK, FLOKI, WIF, BOME, MEME, PEOPLE, MYRO, POPCAT, NOT, TURBO, BRETT, MEW,
   HMSTR, CATI, DOGS, NEIRO, NEIROETH, GOAT, MOODENG, PNUT, CHILLGUY, AI16Z, ZEREBRO, GRIFFAIN, SPX, TRUMP, MELANIA,
   VINE, TST, PENGU, AIXBT, FARTCOIN, PUMP, USELESS, DOOD, ANIME, MOG, BABYDOGE, PURR, JELLY, LAUNCHCOIN, YZY,
   CASHCAT, HPOS, BROCCOLI, MUBARAK** (memecoins, pump.fun or meme-launchpad tokens, tap-game "meme" tokens and NFT
   community tokens: over-inclusive on purpose). Nothing about them is downloaded except the names already seen.
2. **Stablecoins and gold tokens:** PAXG, USTC (and any USD- or gold-pegged name).

**Variants' coin sets:** BTC only; BTC + ETH + SOL; **the top 10 shared perps by volume**: among shared, non-excluded
perps that traded on HL on every day of Jul 3 - Sep 30, 2025 (HL daily candles with trades) and have BN funding files
for Jul - Oct 2025, the 10 with the largest HL notional volume (sum of daily base volume x close) over those 90 days
(the 90 days before the scored period: point-in-time for the scored period; in the fit years it has look-ahead, said
plainly). Written to `universe.json` (committed) before any funding of any coin is read. Volume is read from HL's
daily candles for every candidate (one request each). If BTC, ETH or SOL is not in the top 10, the top 10 are used
as ranked.

## 3. Timing and definitions

- **Funding per UTC day.** Settlements at times in (00:00 t, 00:00 t+1] belong to day t (HL: 24 hourly settlements;
  BN: 08:00, 16:00, 00:00 for 8-hourly coins, all of them for other intervals). The **daily gap** is
  g(t) = fHL(t) - fBN(t), the difference of the day's summed rates (a fraction of notional a day).
  Positive g = HL pays shorts more (or charges shorts less) than BN.
- **Trailing gap known at decision time.** At the close of day t (00:00 UTC t+1, just after both venues' 00:00
  settlements, which are known then), G(t) = (365 / D) x sum of g over days t-D+1..t, in % a year. A window counts
  only if every one of its D days has a complete record on both venues (HL >= 22 settlements, BN all of its
  scheduled ones); otherwise no new pair is opened that day (an open pair is kept).
- **Rule (per coin).** Flat and |G(t)| > X: open at the day-t closes with direction s = sign(G(t)): s = +1 means
  **short on HL, long on BN** (HL's funding is higher); s = -1 the reverse. Open with direction s and s x G(t) < Y:
  close at the day-t closes; if then |G(t)| > X the other way, open the opposite pair at once (both costs charged).
- **Time split.** Shared history May 12, 2023 - Nov 29, 2026 (1,298 days; 2/3 ends Sep 22, 2025, rounded to the
  month end). **Fit (tuning) period: May 12, 2023 - Sep 30, 2025** (873 days; every grid point's first decision is at
  the close of Jun 10, 2023, after the longest 30-day window). **Scored period, once: Oct 1, 2025 - Nov 29, 2026**
  (425 days, ~61 weeks), from fresh capital: the first decision at the Sep 30, 2025 close (using trailing data from
  the fit period, as a trader would have), the start and end transfer costs charged, every pair closed at the
  Nov 29, 2026 close. A coin listed later starts deciding once it has D complete shared days.

## 4. The position, margin, costs and liquidation (fixed now)

- **Capital and slots.** The account starts with **C = $2,000** in USDT on Binance; half is moved to HL as USDC at
  the start (one transfer, cost below). Each coin of a variant has a fixed **slot** of C/n (n = number of coins),
  half of it on each venue. The slot's money on a venue backs that venue's leg (isolated margin = the slot's equity
  on that venue). Idle money and margin **earn nothing** (sensitivity: everything earns T-bills).
- **Leverage 2x per leg (the test).** On opening, q = 2 x (slot equity / 2) / (average of the two closes) coins on
  each venue: each leg's notional is about the slot's whole equity, so the pair earns about the gap on the slot's
  money. Sensitivities (shown, not tested): 1x, 3x and 5x per leg (5x capped at HL's max leverage for the coin).
- **Daily P&L per open slot.** Long leg's venue: +q x (close change on that venue); short leg's venue: -q x (close
  change on that venue); funding: the short leg receives q x close x that venue's day rate, the long leg pays
  q x close x its venue's day rate (negative rates reverse the flow). The two venues' prices differ a little each
  day (basis), and that difference is in the P&L.
- **Rebalancing between venues.** At each close, if either leg's leverage (q x close / that venue's slot equity) is
  above 3.0 (1.5x the target), money is moved from the richer venue so both hold half the slot's equity, and q is
  reset to 2x on both legs (costs on the change in q and on the transfer). At 2x this happens after a move of about
  12% since the last reset.
- **Transfers between venues** (HL withdrawal fee $1 + Binance deposit; or Binance USDC withdrawal fee, taken as $1,
  + HL deposit; plus a USDT/USDC conversion): **$1 + 0.05% of the amount** per transfer. Transfers are netted across
  a variant's slots each day (at most one transfer a day). Start: C/2 moved to HL; end: all HL money moved back.
  HL's minimum deposit is 5 USDC (bridge docs). Transfers take minutes; the daily model ignores that delay.
- **Trading costs, a side, on traded notional (taker, the test):** HL 0.045% (base tier, 14-day volume under $5M),
  BN 0.05% (VIP 0, no BNB discount), plus slippage 0.02% for BTC and ETH, 0.05% for SOL, 0.10% for every other coin,
  on each leg. A BTC pair round trip (open and close both legs) costs about 2 x (0.045% + 0.05% + 2 x 0.02%) = 0.27%
  of notional. **Maker sensitivity (shown, not a test):** HL 0.015%, BN 0.02%, no slippage (every fill as a maker at
  the close: a best case). Also shown: all costs doubled.
- **Liquidation check, every day, on intraday extremes.** Short leg on venue v: liquidated if
  E_v(t-1) - q x (high_v(t) - close_v(t-1)) + min(0, that leg's funding of the day) <= mm_v x q x high_v(t); long
  leg: E_v(t-1) - q x (close_v(t-1) - low_v(t)) + min(0, funding) <= mm_v x q x low_v(t). Maintenance margin:
  **HL mm = max(2%, 1 / (2 x HL max leverage))** from today's `meta` (BTC 40x -> 2%, SOL 20x -> 2.5%, 10x -> 5%,
  5x -> 10%, 3x -> 16.7%); **BN mm = 2% for BTC and ETH, 5% for every other coin** (above Binance's first-tier rates:
  conservative). The check uses last-price candles. For a BN leg that the last price flags, BN's mark-price candle
  for that coin-month is downloaded and decides (Binance liquidates on mark price). HL has no public mark-price
  candles, so **HL's last-price high or low decides** (stricter than HL's oracle-based mark; flagged HL events are
  also shown against Binance's same-day extreme as a rough check, without changing the result).
- **On a liquidation** the whole slot equity on that venue is lost (conservative), the other leg is closed at that
  day's close (costs), and the slot is flat; it may re-open by the rule (with a transfer). **Counted in full** in
  the returns. Any liquidation in the scored period at 2x fails the bar.
- **Closest call:** each day's buffer = how much further (in %) the price would have had to move that day to
  liquidate a leg; the smallest buffer in each period is reported with its date and coin.
- **Delisting or missing data.** A coin whose data end on either venue is closed at the last common close (costs);
  its slot stays idle. A single missing candle day: the last close is carried, no liquidation check that day
  (counted in checks.json).
- **T-bills:** the previous published 13-week coupon-equivalent yield / 365 for each calendar day.

## 5. The variants (k = 5, all frozen before scoring)

| # | Coins | Thresholds |
|---|---|---|
| V1 | BTC only | tuned on the fit period |
| V2 | BTC + ETH + SOL (three slots) | tuned |
| V3 | top 10 shared perps by volume (ten slots) | tuned |
| V4 | BTC + ETH + SOL | **fixed: X = 10% a year, Y = 5%, D = 7 days** (not tuned) |
| V5 | top 10 shared perps | fixed: X = 10%, Y = 5%, D = 7 |

(BTC with the fixed thresholds is a grid point of V1, reported without a verdict. Maker vs taker fees is a
sensitivity, not a test.)

**Grid (fit period only):** X in {5, 10, 20, 40}% a year x Y in {0, X/2} x D in {3, 7, 30} days (24 points; the
fixed setting is one of them). **Selection:** the grid point with the highest Sharpe ratio of weekly net returns in
excess of T-bills (mean / sd x sqrt(52)) on the fit period, on the variant's capital (in the fit, a coin not yet
listed on both venues has an idle slot: its money is left out of that variant's fit return until the coin is listed,
i.e. the fit return is the equity-weighted return of the slots that exist). If the fixed setting is within 0.05 of
the best, it is kept. If no grid point beats T-bills in the fit, the best is still frozen and scored. `fit.py` cuts
every series at Sep 30, 2025 before computing anything and writes `frozen.json` (committed before scoring).

## 6. Nulls, the bar, and what is described

- **Main null: T-bills.** Weekly returns = the run's daily net account returns compounded over consecutive 7-day
  chunks from Oct 1, 2025 (the last chunk partial). Statistic: mean weekly log return of the variant minus T-bills.
  Paired circular block bootstrap (blocks of 4 weeks, 10,000 resamples, seed 20261201), one-sided, centred:
  P = (1 + #{d* - d >= d}) / 10,001. Also reported, uncentred: the share of resamples in which the variant does not
  beat T-bills (d* <= 0).
- **The bar (k = 5, level P < 0.05/5 = 0.01).** A variant **passes** only if, on the scored period: (1) its net
  yearly growth on all the money (both venues, idle included) is above T-bills'; (2) P < 0.01; (3) no simulated
  liquidation at 2x (liquidation losses are in the returns in full regardless). Otherwise "no evidence".
- **Second null: random open/close timing with the same time in market** (reported, not part of the bar).
  For each coin, the rule's scored-period on-spells and off-spells are shuffled (each kind in random order,
  alternated from the same starting state: same number of days in market, same number of opens); each random spell
  takes the direction of the trailing D-day gap at its open (the rule's own information). 10,000 random schedules
  through the same engine and costs; **uncentred position** P_rand = (1 + #{random net return >= the rule's}) /
  10,001, at the same 0.01 level ("does the timing add value?").
- **Also reported against USDC lending** (Aave v3, the same bootstrap; no verdict).
- **Described (computed only after scoring for the scored months; the fit months may be looked at during tuning):**
  per coin and quarter, the average gap HL - BN (% a year), the share of days HL paid shorts more, how often each
  venue's funding was exactly at the 0.01%/8h baseline; persistence (correlation of one week's gap with the next;
  after a trailing 7-day gap above 10%, the realised gap over the next 7 and 30 days in the same direction); how often
  the trailing gap exceeded the cost hurdle (a taker round trip spread over 30 days); for BTC and ETH, Deribit's
  funding against both.

## 7. What gets reported (RESULTS.md)

Per variant, scored period: yearly net return on all the money, $2,000 at the end, vs T-bills and USDC lending, P
values, Sharpe, worst week, worst drawdown, time in market, number of pairs opened, funding gap collected, trading
and transfer costs, number of transfers, liquidations and the closest call; P_rand; the verdict. Every grid point's
fit numbers (fit_results.json). Sensitivities (shown, not tested): maker fees; costs doubled; leverage 1x, 3x, 5x
(liquidations); idle money earning T-bills; $700 and $20,000 accounts (the $1 transfer fee weighs differently).
Calendar-quarter results for the continuous run from Jun 2023. The comparison with T-bills, USDC lending, holding BTC
and SOL, staking SOL (~5% a year) and the memecoin rule (~-5% a trade). Dollars on $2,000; minimum order sizes on each
venue (HL `meta` size decimals and $10 minimum order; Binance's published minimums). Risks in plain words (two
exchanges, a bridge, HL's own incidents and auto-deleveraging, transfers taking time in a crash). Honesty (variants
tried, what was seen when), limits, sources with URLs, files and rerun commands. If anything passes: a sketch of a
forward paper test (propose only).

## 8. Order of work and commits

1. This plan, `common.py`, `probe.py` (commit). 2. `fetch.py universe` (HL candles for the candidates) writes
`universe.json` (commit before any funding is read). 3. `fetch.py` downloads the rest; `prepare.py` builds daily
panels in scratch; `checks.py` writes `checks.json` (commit). 4. `selftest.py` checks the engine on made-up data
(funding sign, costs, transfers, liquidation trigger, rebalance, spell shuffle). 5. `fit.py` (fit period only) writes
`fit_results.json` and `frozen.json` (commit before scoring). 6. `score.py` runs the scored period once and writes
`results.json`; `describe.py` the gap statistics; `report.py` the tables; RESULTS.md (commit).

## Amendments

| When (UTC) | Change | Before any of its data was read? |
|---|---|---|
| Dec 1, 01:53 | Record: this plan was committed at 01:53 UTC (a73d2ba), not "~02:30" as its header guessed. | - |
| Dec 1, ~01:58 | Engine detail: no transfer is made for an imbalance under $5 (HL's minimum deposit) or under 1% of the slot (the legs then run slightly off 2x); after netting a day's transfers across slots, a residual under $5 is treated as a re-split of margin inside each venue (no fee). Without it the engine paid $1 to move 75 cents (self-test). | Yes: written while only made-up test data had been used; no funding, price or volume read. |
| Dec 1, ~02:02 | **Universe (universe.json)**, from names and HL volumes only: 174 shared candidates after removing 33 memecoin names and 2 pegged tokens; 33 lacked BN funding files for Jul-Oct 2025, 17 did not trade on HL every ranking day. **Top 10 by HL notional volume, Jul 3 - Sep 30, 2025: ETH, BTC, SOL, HYPE, XRP, ENA, SUI, LINK, AVAX, AAVE** (next: BNB, CRV, ADA, WLD, LTC). HL max leverage today: BTC 40x, ETH 25x, SOL and XRP 20x, the others 10x (so HL maintenance margin 2%, 2%, 2.5%, 5%). | Yes: no funding of any coin had been read. |
| Dec 1, ~02:18 | Record, no change: the machine restarted at ~02:17 UTC during the downloads (HL: BTC, ETH, SOL, HYPE, XRP done, ENA part-way; BN: BTC, ETH, SOL, HYPE done). Every file on disk was checked (all JSON pages parse, all zips pass their test); the downloads were restarted and skipped the files already present. Nothing had been read from them yet. | Yes. |
| Dec 1, 02:39 (commit b76cb10) | Checks (checks.json), before any return or gap: no missing candle day on either venue; HL's and BN's daily closes never differ by over 2% (largest gap 1.0%, HYPE); HL's modal hourly rate is 0.00125% (the "per hour" units confirmed). **HL settled funding only 3 times a day (8-hourly) from May 12 to Jun 7, 2023**, hourly after: those days count as incomplete, so no window containing them is used (only the fit's first weeks; 30-day windows start on Jul 7, 2023). The November rebuild passes for 9 coins (daily correlation 0.970-0.994) and **fails for AAVE** (median error 0.00061 pp, above 0.0005): as planned, AAVE is not traded after the Oct 31, 2026 close and its rebuilt November days are left out of the description. BN settles HYPE and ENA every 4 hours, the others every 8. HYPE's shared history starts May 30, 2025 (BN listing), ENA's Apr 2, 2024, XRP's Jun 17, 2023, AAVE's Jul 17, 2023. A file-name bug in checks.py (it looked for `BTC_funding_actual.csv`, not `BTCUSDT_...`) was fixed before it produced any output. | - (checks, as planned) |
| Dec 1, ~02:40 | Liquidation rule at work in the fit (fit years only): the BN last-price check flagged 5 coin-months (XRP Jul 2023, SUI Apr and Aug 2024, AAVE Apr 2024, ENA Nov 2024), so their mark-price candles were downloaded as planned. Real liquidations remain in the fit grid: XRP's BN short on Jul 13, 2023 (XRP rose ~100% intraday on the SEC ruling), and in some grid points LINK's HL short on Dec 2, 2024 (+42% intraday on both venues) and SUI/ENA. | Rule applied as written; fit-period data only. |
| Dec 1, ~02:41 | **Engine correction after seeing the first fit grid (no scored data read).** The netting of transfers only netted slots that moved money on the same day; idle slots' money, which sits on both venues, was ignored, so every new pair in a 10-coin variant paid a $1 transfer (the first top-10 grid paid $150-390 in transfer fees over 2.3 years on $2,000, and its best Sharpe was -0.07). PLAN section 4 says transfers are netted across a variant's slots; idle slots now swap their money on one venue for the active slots' surplus on the other (a free re-split inside each venue) before anything is sent (self-test 8b). V1 (one coin) is unchanged. The fit was rerun; the first run's picks for BTC+ETH+SOL (the same: X 5, Y 0, D 30) and top 10 (X 20, Y 0, D 7) are discarded. | No: the first fit grid (fit years only) had been read. No scored-period number had been computed or read. |
| Dec 1, 02:41 (commit 91b9619) | **Frozen (frozen.json, committed before any scored day was computed): V1 = BTC, X 10%, Y 0%, D 7 days** (fit Sharpe vs T-bills 2.21; 9.1% a year vs T-bills 5.0%); **V2 = BTC+ETH+SOL, X 5%, Y 0%, D 30** (1.45; 7.4%); **V3 = top 10, X 10%, Y 0%, D 7** (1.45; 8.8%; it had 1 liquidation in the fit: XRP, Jul 13, 2023; the selection rule does not exclude it); V4, V5 fixed X 10%, Y 5%, D 7. | - |
| Dec 1, ~02:42 | Record: `score.py`'s first run printed V1's and V2's scored results, then stopped at V3 because its BN legs were flagged on last price on Oct 10, 2025 with no mark-price candle (AVAX, ENA, XRP, Oct 2025). Those three were downloaded as planned and `score.py` was run again; V1 and V2 came out identical (the runs are deterministic). On Oct 10, 2025 the mark-price lows were within 0.6 points of the last-price lows (XRP -57%, ENA -76%, AVAX -70% from the previous close), so the liquidations stand. | Rule applied as written. |
| Dec 1, ~02:44 | Record: only the fit grid and the five frozen scored runs stop to ask for mark-price candles. The sensitivities (3x, 5x...), the continuous Jun 2023 - Nov 2026 runs and the 10,000 random-timing runs use Binance's last price where no mark candle was downloaded (stricter); none of them decides a verdict. Looked at after the results (description, not tests): the Oct 9-10, 2025 closes and lows of the 10 coins on both venues, and BTC's and ETH's yearly funding on each venue (a check that the two series are not mixed up). | - |
