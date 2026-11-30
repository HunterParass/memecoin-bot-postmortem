# Beginner trading folklore on BTC, SOL and SPY: results (Nov 30, 2026)

## The answer

1. **No. None of the five famous rules beat just holding by more than luck, after costs, on fresh years.**
   0 of 13 tests passed (the bar was P < 0.0038; the closest was P = 0.16). From Dec 2022, $2,000 held in BTC became
   **$6,982**, in SOL **$10,061** (staked: **$12,229**). From 2017, $2,000 in SPY became **$7,532**.
2. **"CME gaps always fill" is mostly true, and trading it still lost money.** Of 431 weekend gaps (2018 - May 2026),
   **96% filled in the end, 80% within the week, 55% on the first day.** Trading toward every gap was right **84% of
   the time** before costs. But the wins were small (+1.1%) and the misses big (-3.8%): $2,000 became **$569**. Even
   with zero fees it halved. And new gaps stopped in May 2026: CME now trades 24/7.
3. **A high hit rate is not the same as making money.** On SPY, "buy the lower Bollinger Band" was right **87%** of
   the time, RSI 30/70 **89%**, buy-the-dip **100%** of its finished trades. Each turned $2,000 into only
   **$4,060-$4,480**, against **$7,532** for holding. The money sat in cash most of the time while the market rose.
4. **"Buy the dip" wins until the dip that doesn't stop.** BTC bought in Oct 2025 is still **-46%**; SOL bought in
   Jan 2025 is **-70%**. MACD on SOL looked best ($16,762 against $10,061 holding), but that is within luck
   (P = 0.27), and the same MACD lost to holding on BTC ($4,670 vs $6,982) and SPY ($4,144 vs $7,532).
5. **Against your other options:** every rule except CME gaps (-0.6% a trade) did better than the memecoin rule (about
   -5% a trade). None beat holding SPY, BTC or SOL by more than luck; staked SOL (about +5% a year) needs no trades.

**What it means for the owner.** The YouTube rules aren't scams: most made some money in these mostly rising years.
But 10 of the 13 made less than doing nothing: RSI, MACD and Bollinger sit in cash half to four-fifths of the time,
and the dip rule gets stuck. A hit rate means little without the size of the losses: the CME gap trade was right 84%
of the time and still lost 72% of the money. When a video quotes a hit rate, ask two things: how big is the average
loss, and does it beat just holding?

**Next action for you: none.**

---

## The claims next to the money (scored years: BTC and SOL Dec 2022 - Nov 2026, SPY 2017 - Nov 2026)

| What you'll hear | Who says it | How often it was "right" | $2,000 became (holding in brackets) |
|---|---|---|---|
| "CME gaps fill 90-98% of the time" | TradingView post (90%), Cointelegraph (more than 98%), NewsBTC via Ledger (70-80%), CoinMarketCap Academy (at least 65%) | 96% filled in the end, 80% the same week, 55% the first day (431 gaps, 2018 - May 2026) | Trading toward them: **$569** (BTC $6,982) |
| "RSI under 30 = oversold, buy; over 70 = overbought, sell" | Wilder (1978); Fidelity | 80-89% of finished trades (only 5-9 per asset) | BTC $2,860 ($6,982); SOL $2,553 ($10,061); SPY $4,483 ($7,532) |
| "Buy when MACD crosses above its signal line" | Appel; Fidelity | 37-48% (wins bigger than losses) | BTC $4,670; SOL **$16,762**; SPY $4,144 |
| "Price bounces from the lower Bollinger Band to the middle" | Bollinger; Fidelity (20, 2); QuantsEdge; TradingView scripts | 57-87% | BTC $2,584; SOL $1,993; SPY $4,063 |
| "Buy the dip (a 10% fall): it always comes back" | Fidelity (10% = a "correction") | 100% of finished dips got back to the old high; one per asset is still waiting | BTC $6,531; SOL $11,481; SPY $4,423 |

**One-line verdicts to remember:**
- **CME gaps:** they fill 96% of the time; trading them turned $2,000 into $569. And they no longer form.
- **RSI 30/70:** usually right, rarely in the market: $2,860 against $6,982 on BTC, $2,553 against $10,061 on SOL.
- **MACD crosses:** wrong more often than right; beat holding only on SOL, and that's within luck.
- **Bollinger bounce:** right 57-87% of the time, small wins, bigger losses; never close to holding.
- **Buy the dip:** never lost on a finished trade, never beat holding, and can leave you stuck for years.

## How it was done

- **Plan first.** [PLAN.md](PLAN.md) was committed at 20:03 UTC, before any price was downloaded: one textbook setting
  per rule with its source, costs, periods, nulls and the bar. Nothing was tuned.
- **Rules** (daily closes, trade at the next open, long only, all the money in each trade): RSI(14) below 30 buy,
  above 70 sell; MACD(12,26,9) crosses; Bollinger(20,2) close below the lower band buy, close at the middle sell; a
  close 10% under the 52-week high buy, a close back at that high sell. **CME gap:** at the CME reopen (Sunday 17:00
  Chicago) buy BTC if it is below Friday's 16:00 price, short it if above; exit when the price gets back to Friday's
  level, or at the next Friday 16:00. Trades on spot BTC (hourly Binance data), because a $2,000 account can't trade a
  CME contract; fill rates measured on both the CME futures chart (Yahoo BTC=F) and spot.
- **Costs:** crypto 0.10% fee + 0.05% slippage a side (0.30% a round trip); SPY 0.03% a side. Cash earns T-bills
  (SPY) or nothing (crypto). Dividends counted.
- **Periods:** a first look ("report") on BTC 2018 - Nov 2022, SOL Oct 2020 - Nov 2022, SPY May 1993 - 2016, then
  one scored run on BTC and SOL Dec 2022 - Nov 29, 2026 and SPY Jan 2017 - Nov 27, 2026.
- **The bar (13 tests: 4 rules x 3 assets + CME on BTC):** P < 0.05/13 = 0.0038 on all three of: more yearly
  growth than holding and a better Sharpe ratio than holding (paired block bootstrap over weeks, blocks of 4 weeks,
  10,000 resamples), and more money than 10,000 random placements of the rule's own trades (same number, same
  lengths, random times).

## Results, scored period (all after costs)

| Asset | Rule | Hit rate | Avg win / avg loss | Trades a year | Time in market | $2,000 became | Holding | Worst drop (rule / holding) | P | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| BTC | CME gap (both sides) | 65% (84% before costs) | +1.1% / -3.8% | 46 | 22% | **$569** | $6,982 | -74% / -53% | 0.99 | no evidence |
| BTC | RSI 30/70 | 83% | +14.6% / -12.2% | 1.8 | 36% | $2,860 | $6,982 | -31% / -53% | 0.85 | no evidence |
| BTC | MACD crosses | 37% | +12.0% / -3.9% | 14 | 46% | $4,670 | $6,982 | -36% / -53% | 0.71 | no evidence |
| BTC | Bollinger lower -> middle | 75% | +5.7% / -8.5% | 6 | 21% | $2,584 | $6,982 | -43% / -53% | 0.82 | no evidence |
| BTC | Buy a 10% dip | 100% (1 open at -46%) | +63% / - | 1.5 | 86% | $6,531 | $6,982 | -49% / -53% | 0.61 | no evidence |
| SOL | RSI 30/70 | 80% | +30.4% / -38.0% | 1.5 | 34% | $2,553 | $10,061 | -54% / -76% | 0.85 | no evidence |
| SOL | MACD crosses | 48% | +23.4% / -8.1% | 12 | 49% | **$16,762** | $10,061 | -63% / -76% | 0.27 | no evidence |
| SOL | Bollinger lower -> middle | 57% | +11.1% / -8.3% | 6 | 29% | $1,993 | $10,061 | -59% / -76% | 0.91 | no evidence |
| SOL | Buy a 10% dip | 100% (1 open at -70%) | +792% / - | 0.8 | 99% | $11,481 | $10,061 | -75% / -76% | 0.16 | no evidence |
| SPY | RSI 30/70 | 89% | +8.6% / -1.0% | 1.0 | 33% | $4,483 | $7,532 | -29% / -34% | 0.93 | no evidence |
| SPY | MACD crosses | 47% | +3.0% / -1.5% | 11 | 51% | $4,144 | $7,532 | -15% / -34% | 0.93 | no evidence |
| SPY | Bollinger lower -> middle | 87% | +2.0% / -3.6% | 4.6 | 19% | $4,063 | $7,532 | -29% / -34% | 0.93 | no evidence |
| SPY | Buy a 10% dip | 100% (1 open, just bought) | +13.9% / - | 0.6 | 38% | $4,423 | $7,532 | -28% / -34% | 0.94 | no evidence |

P is the largest of the three test P values. Every rule's own P values, the random-timing medians, the report
period, the variants and the sensitivities are in [TABLES.md](TABLES.md).

- **Random timing.** The smallest random-timing P was MACD on SOL (0.048, against a bar of 0.0038), and it did not
  beat holding by more than luck (P = 0.27 on growth, 0.23 on Sharpe).
- **Smaller drops, smaller gains.** Most rules fell less than holding at their worst (SPY MACD -15% against -34%),
  because they were in cash a lot. That came with far less money, and none had a clearly better Sharpe ratio.
- **Report period (the first look, 2018-2022 crypto, 1993-2016 SPY):** the same picture. CME gaps turned $2,000 into
  $195; Bollinger on BTC $593 (holding $2,499); MACD beat holding on BTC ($6,071) and SOL ($15,247 against $11,671),
  but within luck (P 0.18 and 0.43). Bollinger on SPY beat random timing (P = 0.007) but made $9,948 against $15,816
  for holding.
- **The CME gap trade, side by side (scored):** buying weekend drops made +20% over 4 years (75 trades); shorting
  weekend rises lost 76% (107 trades). In 2018-2022 both sides lost about 70%. No side is reliable.
- **Variants (no verdict):** RSI's "cross back" version on BTC won all 6 trades ($4,555); waiting for a 20% dip beat holding
  on BTC and SOL in this sample ($7,089, $15,772; untested); Bollinger exiting at the upper band, MACD only below
  zero and a one-year hold after the dip beat holding on none of the three. The CME rule with no time limit ("they always fill, so wait")
  went to **$0** in both periods: a short opened against a tiny gap in Jan 2023 waited for BTC to come back to
  $16,931; it doubled first.
- **Sensitivities:** trading at the signal's own close, crypto cash earning 5%, and 1- or 13-week bootstrap blocks
  change no verdict. With **zero costs** the CME trade still lost half ($983): it isn't the fees, it's the shape.

## Against holding, staking and the memecoin rule

| Over the scored years, $2,000 in... | Became | A year | Worst drop |
|---|---|---|---|
| Holding BTC (Dec 2022 - Nov 2026) | $6,982 | +37% | -53% |
| Holding SOL | $10,061 | +50% | -76% |
| Staked SOL (~5% a year on top) | $12,229 | +57% | -75% |
| Holding SPY (2017 - Nov 2026) | $7,532 | +14% | -34% |
| Best folklore rule (MACD on SOL; within luck) | $16,762 | +70% | -63% |
| Worst folklore rule (CME gaps on BTC) | $569 | -27% | -74% |

- **The memecoin rule** loses about -5% a trade. The folklore rules averaged -0.6% a trade (CME gaps) to +17% (RSI on
  SOL, 5 trades). So almost all of them are better than the memecoin rule, and none is better than holding.
- **Staking SOL** (about +5% a year, paid in SOL) beat every SOL rule except MACD's lucky-looking run, and needs no
  trades.
- **Round 6's trend rules** (the 200-day average and crossovers, not redone here) told the same story: they cut
  crashes but gave up growth.
- These were mostly rising years (BTC x3.5, SOL x5, SPY x3.8). In falling years, rules that sit in cash lose less
  than holding; that is "holding less", not skill.

## What it would take in practice with $700-$2,000

- **Costs:** a crypto round trip costs about 0.3%, so **$2-6 a trade**. MACD on crypto (12-14 trades a year) costs about
  $70-85 a year on $2,000; the CME trade (about 46 a year) cost about **14% of the money a year** (about $280 on
  $2,000), before losing on the trades themselves. SPY trades cost cents at commission-free brokers (fractional shares exist at many).
- **Time:** check the daily close every day (crypto closes at 00:00 UTC); the CME trade meant being at the screen
  every Sunday evening, Chicago time, and placing an order at Friday's level.
- **Shorting:** half the CME trades were shorts, which need a margin or futures account; not available everywhere,
  and a short can lose more than it can make.
- **Taxes:** in most places every sale is a taxable event: about 1-2 sales a year for RSI and the dip, 5-6 for
  Bollinger, 11-14 for MACD, 46 for CME gaps.
- **Tools:** all four indicators are free on any charting site. That's part of the problem: everyone sees the same
  signal at the same time.

## Honesty

- **What was seen when (UTC, Nov 30):** the plan was committed at 20:03 before any download. Data checks (prices
  only) and the self-tests were committed at 20:14, with no return computed. The report periods were computed and read
  at about 20:15 (cut at their end dates, so nothing later was visible); `frozen.json`, with the code's hash, was
  committed at 20:16. The scored periods were computed once at about 20:17. The script was then rerun once only to
  read a warning's text; it is deterministic (fixed seeds), so the numbers were the same.
- **Amendments** (all in PLAN.md): the data rule on days with missing hours was triggered (Binance downtime in
  2018-2021) and investigated; method unchanged. A loader bug moved Yahoo's summer futures bars back one day; fixed
  before any return. After seeing the report period, the CME "no time limit" variant got a floor (a short can't lose
  more than all its money). No frozen rule changed.
- **Variants tried:** 5 for the daily rules and 3 for CME gaps, all listed in the plan before any data, all reported,
  none with a verdict. Sensitivities: same-close trading, zero costs, crypto cash at 5%, 1- and 13-week blocks.
- **Before starting** I knew the big moves from general knowledge (crypto falls in 2018 and 2022, the 2024-25 highs;
  SPY's 2020 and 2022 falls) and that earlier rounds here found nothing that beats holding.

## Limits

- **Few trades for the slow rules:** RSI and the dip made 3-10 trades per asset in the scored years. The test can only
  catch a big edge; a small one would go unseen. The CME trade (182 trades) and MACD (49-109) give firmer answers.
- **One textbook setting per rule.** Other settings could look better in hindsight; that is exactly the trap.
- **CME gaps:** the trade used spot prices at the CME times; spot and the futures chart agreed on the gap's direction
  89% of the time (the rest are tiny gaps). Yahoo's futures close looks like CME's ~15:00 settlement price, as most
  charts show it. Funding on shorts was ignored (shorts usually receive it: a small, conservative choice).
- **No taxes**, no exchange risk, USDT taken as $1. Daily data only; next-open fills with the slippage above.
- **The years:** a mostly rising market for all three assets. The verdict "less than holding" is about these years.

## Sources

- Cointelegraph, "What are Bitcoin CME gaps?" (via TradingView news):
  https://www.tradingview.com/news/cointelegraph:9d1ce1efd094b:0-what-bitcoin-cme-gaps-are-and-how-they-influence-price-movements/
- CoinMarketCap Academy, "What are Bitcoin CME gaps and how to trade them":
  https://coinmarketcap.com/academy/article/what-are-bitcoin-cme-gaps-and-how-to-trade-them
- TradingView, "90% of CME gaps have filled in the past!" (Nov 2021):
  https://www.tradingview.com/chart/BTC1%21/PGH7UhIZ-90-of-CME-gaps-have-filled-in-the-past-Bitcoin-CME/
- Ledger Academy, CME gap article (24/7 trading from May 29, 2026; "70-80%" citing NewsBTC):
  https://www.ledger.com/academy/topics/economics-and-regulation/cme-gap-funding-rates
- BeInCrypto via Yahoo Finance, "Bitcoin's First CME Gap-Free Monday..." (May 31, 2026):
  https://finance.yahoo.com/markets/crypto/articles/bitcoin-first-cme-gap-free-174649486.html
- Fidelity Learning Center: RSI https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/rsi ;
  MACD https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/macd ;
  Bollinger Bands https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/bollinger-bands ;
  stock market correction https://www.fidelity.com/learning-center/smart-money/stock-market-correction
- Wilder, *New Concepts in Technical Trading Systems* (1978), via https://en.wikipedia.org/wiki/Relative_strength_index ;
  Appel (MACD, 1979); Bollinger, *Bollinger on Bollinger Bands* (2001).
- QuantsEdge, "Mean Reversion Strategy": https://quantsedge.gitbook.io/quantsedge-docs/trading-strategies/strategy-mean-reversion
- Data: Binance public data https://data.binance.vision (BTCUSDT, SOLUSDT hourly); Yahoo Finance chart API
  (SPY, ^IRX, BTC=F); cross-checks: Coinbase Exchange public candles, stockanalysis.com (SPY), Binance daily candles.

## Files and rerun

In `research/quant/round8/folklore/`:
- `PLAN.md` (the plan and its Amendments), `RESULTS.md` (this), `TABLES.md` (every number).
- `fetch.sh` (downloads), `checks.py` -> `checks.json` (price checks), `common.py` (all logic), `selftest.py`,
  `report_period.py` -> `report_period.json` + `frozen.json`, `score.py` -> `results.json`, `report.py` -> `TABLES.md`.

```
cd research/quant/round8/folklore
S=<an empty scratch folder>
bash fetch.sh $S && bash fetch.sh $S binance1d          # ~6 minutes, ~12 MB, about one request a second
export R8FOLK_RAW=$S
python -I selftest.py                                     # prints "all ok"
python -I checks.py
nice -n 10 python -I report_period.py                     # also rewrites frozen.json (new timestamp, same choices)
nice -n 10 python -I score.py                             # refuses to run if common.py changed after frozen.json
python -I report.py
```
Everything runs in under a minute on one core. Raw downloads were deleted at the end.
