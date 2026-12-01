# Funding gap between Hyperliquid and Binance: does a price-neutral pair beat T-bills?

Round 8, Dec 1, 2026. Plan: PLAN.md (committed before any funding rate was read; changes in its Amendments table).
All tables: TABLES.md.

## The answer

1. **No.** None of the 5 versions beat T-bills on the 14 months they weren't tuned on (Oct 2025 - Nov 2026).
   The best, BTC only, turned $2,000 into **$2,003**. T-bills made **$2,091**, lending USDC **$2,083**.
2. **The gap was real, then it shrank.** Hyperliquid charged BTC longs about **twice** what Binance did: 18% a year
   against 9% in mid-2023 to Sep 2025. So "short on Hyperliquid, long on Binance" paid about 9% a year then (the
   same rule made 11% in 2024). In the test months the gap fell to **2.6% a year**, below T-bills (3.9%). The rule
   only traded on 51 of 425 days.
3. **Altcoins paid more, but one crash wiped that out.** On Oct 10, 2025 XRP, ENA and AVAX fell 58-77% within the day.
   The long legs on Binance were liquidated. The top-10 versions lost **7% of the money that week** and ended at
   **$1,835-1,855**.
4. **Costs are not the problem; the gap is.** With the cheapest (maker) fees, BTC made 0.3% a year. Even if all the
   idle money had earned T-bills, it would just tie T-bills (4.0% vs 3.9%).
5. **Random on/off timing did as well.** The rule's timing beat random timing for none of the 5 versions (best P = 0.06).

**What it means for the owner:** the gap between the two exchanges is a real, steady payment: Hyperliquid's longs pay
more. But it shrank from ~9 points a year to ~2-3 points, and that is now less than T-bills. You'd also need two
exchange accounts, a bridge, and daily babysitting. Idle dollars: T-bills or a big USDC lender. Idle SOL: staking
(~5% a year). This is one more test with nothing that beats the simple choice after costs.

**Next action for you: none.**

## How it was done

- **The trade.** The same coin has a "perpetual" on both exchanges. Each pays funding: longs pay shorts (or the
  reverse). Hyperliquid pays every hour, Binance every 8 hours (4 for some coins). If Hyperliquid's funding is
  higher, you short there and go long the same amount on Binance. Price moves cancel. You keep the difference.
- **Money.** $2,000 starts on Binance. Half goes to Hyperliquid as USDC. Each coin gets an equal slot, half on each
  exchange, at 2x leverage on each leg. So each leg is about the size of the slot. Idle money earns nothing.
- **The rule.** Every day at 00:00 UTC: if the last D days' gap is above X% a year, open the pair (short where
  funding is higher). Close when the gap in your direction drops below Y%.
- **Upkeep.** If a leg's leverage goes above 3x (after a ~12% move), money moves between the exchanges and both legs
  reset to 2x. Each transfer costs $1 + 0.05% (Hyperliquid's $1 withdrawal fee, or Binance's, plus a USDT/USDC swap).
  Small imbalances and transfers going opposite ways are netted.
- **Costs.** Taker fees: Hyperliquid 0.045%, Binance 0.05% a side. Slippage 0.02% (BTC, ETH), 0.05% (SOL), 0.10%
  (others) a side, on each leg. A BTC round trip (open and close both legs) costs ~0.27% of the position.
- **Liquidation.** Each day, each leg is checked against that day's high (short leg) or low (long leg). Maintenance
  margin: Hyperliquid's own (2-5% for these coins), Binance 2% (BTC, ETH) or 5% (others). When Binance's last price
  flagged a liquidation, its mark price decided (Binance liquidates on mark price). If a leg is liquidated, all its
  margin is lost and the other leg is closed.
- **Five versions, fixed in advance (k = 5).** V1 BTC; V2 BTC+ETH+SOL; V3 the top 10 shared perps by Hyperliquid
  volume (memecoins excluded by a list written before any data); V4 and V5 = V2 and V3 with fixed thresholds
  (open above 10% a year, close below 5%, 7-day window). V1-V3 were tuned on **Jun 2023 - Sep 2025** (24 settings
  each). All five were then scored once on **Oct 1, 2025 - Nov 29, 2026** (425 days, 61 weeks).
- **The bar.** Beat T-bills over the scored months with P < 0.01 (block bootstrap over weeks; 0.05 split over 5
  versions), and no liquidation at 2x. Also compared with USDC lending and with random on/off timing (same days in
  the market).
- **Data.** Hyperliquid's public API (hourly funding from **May 12, 2023**, the first day it has; daily candles),
  Binance's public archive (funding and candles; November 2026 funding rebuilt from the premium index and checked
  against Sep-Oct), Deribit's public API (BTC, ETH funding, for comparison), US Treasury bill rates, DefiLlama (Aave
  USDC). No accounts, no keys.

## Results: the scored months (Oct 1, 2025 - Nov 29, 2026), after all costs

| Version | Frozen setting | Yearly | $2,000 becomes | vs T-bills (3.9%) | P vs T-bills | P random timing | Days in market | Worst week | Closest call / liquidations | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| V1 BTC | open > 10%, close < 0%, 7 days | +0.1% | $2,003 | -3.8 pts | 1.00 | 0.51 | 51 of 425 | -0.1% | 32% (BTC, Nov 21, 2025); none | no evidence |
| V2 BTC+ETH+SOL | open > 5%, close < 0%, 30 days | +0.6% | $2,014 | -3.3 pts | 1.00 | 0.60 | 903 coin-days of 1,275 | -0.2% | 12.5% (SOL, Oct 10, 2025); none | no evidence |
| V3 top 10 | open > 10%, close < 0%, 7 days | **-6.3%** | $1,855 | -10.2 pts | 0.92 | 0.94 | 1,457 of 4,250 | **-7.1%** (Oct 8-14, 2025) | **3 liquidations** (XRP, ENA, AVAX, Oct 10, 2025) | no evidence |
| V4 BTC+ETH+SOL, fixed | open > 10%, close < 5%, 7 days | -0.3% | $1,992 | -4.2 pts | 1.00 | 0.06 | 59 of 1,275 | -0.1% | 14.6% (SOL, Oct 10, 2025); none | no evidence |
| V5 top 10, fixed | open > 10%, close < 5%, 7 days | **-7.1%** | $1,835 | -11.0 pts | 0.92 | 0.89 | 592 of 4,250 | **-7.1%** (Oct 8-14, 2025) | **3 liquidations** (same) | no evidence |

- In every version, 100% of bootstrap resamples failed to beat T-bills (the uncentred position).
- **Where the money went (V1):** funding collected $10.40, trading costs $5.00, transfers $3.20 (in and out once).
  The rule was flat 88% of the days, and idle money earns nothing.
- **V3/V5 on Oct 10, 2025:** they were short on Hyperliquid and long on Binance in XRP, ENA and AVAX. Binance's
  lows that day were 58%, 77% and 70% below the previous close (mark price nearly the same). A 2x long dies at about
  -47%. Those three slots lost all their Binance margin (about $100 each) at once.
- **Random timing:** 79% of random schedules on the top 10 were also liquidated somewhere. The danger is holding
  altcoin legs at 2x, not the rule's timing.

### The same rules, year by year (one continuous run from Jun 10, 2023; before Oct 2025 is the tuning period for V1-V3)

| Year | V1 BTC | V2 BTC+ETH+SOL | V3 top 10 | V4 fixed | V5 fixed | T-bills |
|---|---|---|---|---|---|---|
| 2023 (from Jun 10) | +6.2% | +4.6% | +9.7% | +6.1% | +8.7% | +3.1% |
| 2024 | **+11.3%** | +10.3% | +5.2% | +7.2% | +3.9% | +5.2% |
| 2025 | +4.5% | +2.8% | -6.6% | -0.1% | -7.5% | +4.3% |
| 2026 (to Nov 29) | -0.1% | +0.6% | -0.2% | -0.1% | -0.9% | +3.6% |

The top-10 continuous run was also liquidated on XRP on Jul 13, 2023 (XRP doubled intraday on a court ruling)
and on 5 coins on Oct 10, 2025.

### Sensitivities (shown, not tested; TABLES.md section 2)

| Change (V1 BTC unless said) | Yearly | vs T-bills |
|---|---|---|
| Maker fees, no slippage | +0.3% | -3.6 pts |
| All costs doubled | -0.2% | -4.1 pts |
| Idle money and margin earn T-bills | +4.0% | +0.1 pts (P 0.31) |
| V2 with idle money earning T-bills | +4.5% | +0.6 pts (P 0.08) |
| 3x leverage | +0.2% (V1); V2 -5.4% with 1 liquidation (SOL, Oct 10, 2025) | |
| 5x leverage | +0.1% (V1); V2 -25.6% with 9 liquidations; V3 -39.7% with 62 | |
| $700 account | -0.05% ($699.60 at the end) | -4.0 pts |
| $20,000 account | +0.2% | -3.7 pts |

## The funding gap itself (HL minus Binance, % a year of the position)

| Coin | Tuning months: HL / Binance / gap | Scored months: HL / Binance / gap | Days HL paid more (scored) | Weekly gap repeats next week |
|---|---|---|---|---|
| BTC | 18.1 / 8.9 / **9.2** | 6.2 / 3.7 / **2.6** | 76% | 86% of weeks |
| ETH | 18.1 / 9.4 / 8.7 | 6.3 / 2.6 / 3.6 | 81% | 79% |
| SOL | 18.2 / 7.7 / 10.5 | 0.5 / -0.9 / 1.4 | 61% | 79% |
| HYPE | 19.5 / 15.9 / 3.6 | 9.9 / 6.1 / 3.7 | 70% | 73% |
| XRP | 11.9 / 10.1 / 1.8 | 3.4 / 0.7 / 2.7 | 66% | 73% |
| ENA | -10.2 / -20.4 / 10.2 | 3.9 / -1.0 / 4.9 | 73% | 76% |
| SUI | 9.7 / 6.9 / 2.8 | 5.1 / 3.2 / 1.9 | 64% | 77% |
| LINK | 18.6 / 10.1 / 8.5 | 9.6 / 4.7 / 4.9 | 83% | 87% |
| AVAX | 10.6 / 6.9 / 3.7 | 2.7 / -0.6 / 3.3 | 67% | 78% |
| AAVE | 19.8 / 9.1 / 10.7 | 9.3 / 2.9 / 6.4 | 91% | 96% |

- **Which venue pays more:** Hyperliquid. Its longs paid more on more than half of the days for every coin
  (56-91%, by coin and period). Both exchanges add the same 0.01% per 8 hours (11% a year) when prices are calm.
  Hyperliquid's hourly rate sat exactly there in 42-67% of hours; Binance's funding averaged lower.
- **How persistent:** quite. A week's gap predicts the next week's (correlation 0.6-0.75 for 8 of the 10 coins;
  HYPE 0.33, ENA 0.44). After BTC's 7-day gap
  topped 10% a year in the tuning months, the next 30 days averaged 11% in the same direction. But in the scored
  months BTC's 7-day gap was above 10% on only **4 days** (41% of days before).
- **How often it beats costs:** a BTC round trip spread over a month costs ~3.3% a year. BTC's 7-day gap beat that
  on 84% of tuning days and 47% of scored days. To beat T-bills too, it needs ~7% a year. In the scored months the
  average gap was below that for every coin.
- **Deribit (a third exchange, BTC/ETH):** BTC funding averaged 6.8% a year on Deribit, 7.1% on Binance and 13.7% on
  Hyperliquid (May 2023 - Nov 2026). Hyperliquid is the odd one out; Binance and Deribit pay about the same.

## The comparison (Oct 1, 2025 - Nov 29, 2026)

| Option | Yearly | $2,000 becomes | Worst drop | Main risk |
|---|---|---|---|---|
| Funding-gap pair, BTC (V1) | +0.1% | $2,003 | -0.2% | two exchanges, a bridge, upkeep |
| Funding-gap pair, top 10 (V3) | -6.3% | $1,855 | -7.4% | one crash liquidating altcoin legs |
| **US T-bills (13-week)** | **+3.9%** | **$2,091** | 0% | almost none (in US dollars) |
| USDC lending (Aave v3, interest only) | +3.6% | $2,083 | ~0% | the lending contract; USDC's peg |
| Round 8's carry (long spot, short Binance perp, BTC; Dec 2022 - Nov 2026) | +4.6% | (4 years) | -0.4% | the exchange; it trailed T-bills in 2025-26 |
| Hold BTC (Binance spot) | -42.4% | $1,052 | -53% | price |
| Hold SOL | -60.2% | $684 | -74% | price |
| Staked SOL (SOL + ~5% a year, round 4) | ~-58% | ~$720 | -74% | price; the staking pool |
| The memecoin bot's rule | ~-5% a trade | - | - | - |

In these 14 months coins fell hard, so every dollar option beat holding coins. The pair is a dollar position:
compare it with T-bills and USDC lending. It lost to both.

## What it would take in practice with $700-$2,000 (no country assumed)

- **Two accounts.** A Binance account with futures enabled (identity checks) and a self-custody wallet for
  Hyperliquid, funded with USDC through its bridge (from Arbitrum; minimum deposit 5 USDC). Perpetual futures are
  restricted for ordinary investors in some countries, and each exchange has its own rules on who may use it: check
  both first.
- **Doing it.** Put half the money on each exchange. Open the short where funding is higher and the long on the
  other, same coin amount, at 2x. Check daily. After a ~12% price move, move money from the winning side to the
  losing side ($1 fee and a few minutes each way). Setup about an hour; a few minutes a day after.
- **Minimum sizes.** Hyperliquid: about $10 per order (third-party docs); sizes in steps of 0.00001 BTC, 0.0001 ETH,
  0.01 SOL (its `meta`). Binance perpetuals: $100 minimum on BTC, $20 on ETH, $5 on most others (Binance, Nov 2023).
  At $700 in BTC, each leg is ~$700, enough. Ten coins at $700 would mean $70 slots, below Binance's BTC minimum.
- **The money.** On $2,000 the BTC rule made **$3** in 14 months; T-bills made **$91**. In 2024 (a tuning
  year) the same rule would have made ~$225 against ~$104 from T-bills. That year is gone.

## The risks in plain words

- **Two exchanges at once.** Half the money sits on Binance, half on Hyperliquid. If either freezes or fails, one leg
  is gone and the other is unhedged.
- **A bridge.** Money reaches Hyperliquid through its own bridge, run by its validators. If it's hacked or paused,
  you can't move money between the two sides.
- **Crashes break the hedge.** On Oct 10, 2025 altcoins fell 58-83% for a few minutes on both exchanges. A 2x long
  is liquidated at about -47%, before you can move money over. That day Hyperliquid also used auto-deleveraging: it
  force-closed about $2.1 billion of winning positions to cover losers. A hedged trader can lose the winning leg
  that way and be left with only one side.
- **Hyperliquid's own incidents.** Jul 29, 2025: its API stalled for ~37 minutes and traders couldn't close
  positions (it refunded ~$2M). Mar 2025: validators delisted JELLY at a price they chose. Rules can change in a
  crisis.
- **The stablecoins.** Binance's side is in USDT, Hyperliquid's in USDC. Swapping costs a little; a depeg costs more.

## Honesty

- **Known before (in the plan):** round 4 found Hyperliquid's SOL funding at 13% then 3.8% a year, and round 8's carry
  found Binance's funding near T-bills in 2025-26. I expected small gaps on BTC/ETH and bigger, shakier ones on
  altcoins. The gap on BTC was bigger than I expected in 2023-24 and as small as expected later.
- **Everything tried:** 5 frozen versions (all with verdicts) and 72 tuning settings (24 per coin set, all in
  TABLES.md, no verdicts), plus the planned sensitivities.
- **One correction after seeing the tuning results (before any scored number):** the first engine paid a $1 transfer
  for every new pair in a 10-coin portfolio, even when idle money already sat on the right exchange. I fixed the
  netting and re-ran the tuning. The top-10 pick changed from (open 20%, 7 days) to (open 10%, 7 days). V1 was not
  affected. Logged in PLAN.md.
- **Scoring ran twice, identically:** the first run printed V1 and V2, then stopped to fetch three Binance mark-price
  files for Oct 2025 (the planned rule). The rerun gave the same V1 and V2 numbers.
- **What was seen when:** plan committed 01:53 UTC before any funding was read; universe (names and volumes) 02:04;
  data checks 02:39; tuning and frozen picks 02:41; scored once after that. A machine restart at ~02:17 interrupted
  the downloads; every file was checked and the downloads resumed (logged).
- **Blinding:** nothing about pump.fun, memecoin trading results or the owner's bot was opened. 33 memecoin names (PUMP
  among them) were excluded by a list written from names only; no memecoin funding or price was downloaded (only a volume
  count for ranking, which skipped them).

## Limits

- **Daily data.** Positions change only at 00:00 UTC; the liquidation check uses the day's high or low against the
  previous close's margin. Intraday the real risk is worse (you can't move money mid-crash), or slightly better
  (you could add margin before a slow move).
- **Hyperliquid's liquidation check uses its last-traded price** (no public mark-price candles): stricter than its
  real rule. It never decided a scored result: all scored liquidations were on Binance legs, decided by mark price.
- **Auto-deleveraging, outages and transfer delays are not modelled.** They would only make results worse.
- **14 scored months** is a short sample. The verdict doesn't hinge on it: the gap fell below T-bills.
- **Hyperliquid's history starts in May 2023**, and its first 4 weeks had 8-hourly funding (not used).
- **AAVE:** Binance's November 2026 funding rebuild failed its check, so AAVE stopped trading after Oct 31 (as planned).
- **The top-10 list** used volume from Jul-Sep 2025, so the tuning months have look-ahead; the scored months don't.
- **Taxes** are not modelled.

## Sources

- Hyperliquid public API: `POST https://api.hyperliquid.xyz/info` (`meta`, `fundingHistory`, `candleSnapshot`).
  Docs: fees https://hyperliquid.gitbook.io/hyperliquid-docs/trading/fees ; funding
  https://hyperliquid.gitbook.io/hyperliquid-docs/trading/funding ; bridge (5 USDC minimum)
  https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/bridge2 ; $10 minimum order (third-party):
  https://docs.chainstack.com/docs/hyperliquid-order-precision . The $1 withdrawal fee: round 7's vault study
  (research/quant/round7/vaults/RESULTS.md).
- Binance public data: https://data.binance.vision (USD-M fundingRate, klines, premiumIndexKlines, markPriceKlines);
  spot candles https://data-api.binance.vision/api/v3/klines . Fees (VIP 0: 0.02% maker, 0.05% taker):
  https://www.binance.com/en/support/faq/360033544231 . Minimum order sizes:
  https://www.binance.com/en/support/announcement/updates-on-minimum-notional-value-for-btcusdt-and-ethusdt-perpetual-contracts-2023-11-02-e4384cba297a4bd2a154be644d5d76f9
- Deribit public API: https://www.deribit.com/api/v2/public/get_funding_rate_history (BTC-PERPETUAL, ETH-PERPETUAL).
- US Treasury daily bill rates: https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2025/all?type=daily_treasury_bill_rates&field_tdr_date_value=2025&page&_format=csv (one file a year).
- DefiLlama, Aave v3 USDC: https://yields.llama.fi/chart/aa70268e-4b52-42bf-a116-608b370f9501
- Incidents: Oct 10, 2025 auto-deleveraging: https://arxiv.org/pdf/2512.01112v3 and
  https://protos.com/outdated-algorithm-caused-650m-excess-losses-on-hyperliquid-report ; Jul 29, 2025 API outage:
  https://www.theblock.co/post/364861/hyperliquid-outage-refund and
  https://cointelegraph.com/news/hyperliquid-reimburses-2m-crypto-traders-outage ; JELLY:
  https://www.theblock.co/post/348314/hyperliquid-delists-jellyjelly-memecoin-amid-whale-manipulation-fiasco
- Earlier rounds: research/quant/round8/carry/RESULTS.md, research/quant/round4/beyond/RESULTS.md,
  research/quant/round7/vaults/RESULTS.md.

## Files and rerun

Folder: research/quant/round8/fundarb/. Raw downloads go to a scratch folder (`R8FUNDARB_SCRATCH` to change it;
deleted after this study). Run with `/home/user/ClaudeBot/.venv/bin/python -I`:

1. `probe.py` (metadata only), `fetch.py universe` (writes universe.json), `fetch.py hl` (~600 requests at one per
   2.5 s), `fetch.py binance` (~1,400), `fetch.py deribit`, `fetch.py rates`; then the mark-price months the
   liquidation rule asks for: `fetch.py mark XRPUSDT 2023-07`, `SUIUSDT 2024-04`, `AAVEUSDT 2024-04`,
   `SUIUSDT 2024-08`, `ENAUSDT 2024-11`, `AVAXUSDT 2025-10`, `ENAUSDT 2025-10`, `XRPUSDT 2025-10`.
2. `prepare.py` (daily panels), `checks.py` (checks.json), `selftest.py` (engine checks on made-up data).
3. `fit.py` (tuning months only; fit_results.json, frozen.json; stops and names any mark-price month it needs).
4. `score.py` (scored months; results.json), `describe.py` (describe.json), `report.py` (TABLES.md).

Files: PLAN.md, RESULTS.md, TABLES.md, universe.json, checks.json, fit_results.json, frozen.json, results.json,
describe.json, and the scripts (common.py, probe.py, fetch.py, prepare.py, checks.py, engine.py, load.py,
selftest.py, fit.py, score.py, describe.py, report.py).
