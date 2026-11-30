# Stablecoin depegs: buying dollar coins below $1 (results, Nov 30, 2026)

## The answer

1. **No. Buying stablecoins when they slip below $1 did not beat T-bills by more than luck.** 0 of 5 tests passed.
   Three had enough dips for a verdict and all failed (P = 0.28 to 0.38; the bar was P < 0.01). The other two
   ("fiat-backed only": 7 dips; "top 3 coins only": 2 dips) had too few dips to judge at all.
2. **Most dips do come back, fast.** 9 in 10 of the 58 dips in 2022-2026 ended in a small win: typically **+2.3% in
   about 4 days**. Example: USDC in March 2023. A once-a-day check bought at $0.961 and sold two days later for
   **+3.3% ($66 on $2,000)**.
3. **About 1 in 10 never came back, and each of those wiped out about 35 wins.** 6 of 58 lost 55-99%: UST (May 2022,
   **-96%**), HUSD (a "fiat-backed" coin, Oct 2022, -92%), USDX and deUSD (Nov 2025, -99% and -88%), USR (Mar 2026,
   -63%) and pmUSD (May 2026, -55%).
4. **The headline average (+3.5% a dip) is not real money.** It comes from three one-day errors in the free price
   data (for example a coin shown at $0.24 for a single day). Without them, $2,000 into each of 55 dips (**$110,000
   in all**) ended **-$7,263: -6.6% a dip**, about the same as the memecoin rule's -5%. Buying only the deep panics
   (below $0.95) was worse: -24% a dip.
5. **Before 2022 it looked like free money**: 34 dips, almost all small wins, worst -8%. Then the deaths came.
   Over the same 2022-2026 years, **$2,000 in T-bills became $2,429** with no risk.

**What it means for the owner.** "Buy the stablecoin panic" has the same shape as the memecoin bot: many small wins,
then one loss that erases dozens of them. The price alone can't tell you which dip comes back. HUSD was "backed by
dollars" and died; most "algorithmic" dips recovered, except the biggest one (UST). The only real edge would be
judging an issuer's reserves and its redemption desk live, in a panic. That is professional work, not a rule for a
$2,000 account. Spare dollars are better in T-bills or a plain dollar balance.

**Next action for you: none.**

---

## How it was done

- **Plan first** (`PLAN.md`, committed at 20:32 UTC before any price was read): the coin list, the event rule, the
  costs, the 5 tests and the bar, all fixed in advance. Later changes are in its Amendments table with their times.
- **Coins:** every dollar stablecoin on DefiLlama's list (356 after removing bridged copies). A coin counts on a day
  only if it had at least **100 million tokens** in circulation the day before (a count of tokens, not valued at the
  price). 95 coins qualified at some point.
- **Price:** one price a day at 00:00 UTC (a person checking once a day): DefiLlama's daily stablecoin price from
  Dec 30, 2020 (the only free history that covers every coin); before that Binance's price against USDT times USDT's
  dollar price on Kraken. USDT itself 2018-2020: Kraken's last USDT/USD trade before midnight.
- **The rule:** a coin is "armed" after a day at or above $0.995. Buy $2,000 on the first day it is below **$0.98**
  (test 4: $0.95). Sell on the first day back at **$0.995** or more, else after **90 days** at whatever price.
  After selling, buy that coin again only after it has been back at $0.995. Dead coins are counted in full.
- **Costs:** 0.1% fee a side plus slippage that widens in a panic: 0.05% + 10% of the discount (0.25% at $0.98,
  1.25% at $0.88, 5% at $0.50), both ways.
- **The 5 tests (k = 5, bar P < 0.05/5 = 0.01):** (1) all coins, < $0.98; (2) fiat-backed only (DefiLlama's label);
  (3) the 3 biggest stablecoins on the day; (4) all coins, < $0.95; (5) "buy every panic": every dip, $2,000 each,
  sold exactly 30 days later.
- **Time split:** 2018-2021 dips = the "fit years" (nothing was fitted; shown as what someone saw in January 2022);
  Jan 2022 - Nov 2026 = scored once.
- **The bar:** at least 10 dips in at least 8 separate episodes, and the average gain over T-bills (per dip and per
  locked dollar-year) above zero with P < 0.01 by a bootstrap that resamples **episodes** (coins that fall on the
  same days, like March 2023, count as one draw, since they are not independent).
- **Null 2:** the same coins bought on random calm days and held as long.

## Results: the five tests (scored years, Jan 2022 - Nov 2026)

| # | Test | Dips | Episodes | Average a dip | Median | Worst | Won | Average over T-bills | P | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | all coins, < $0.98 | 58 | 33 | +3.5% | +2.3% | -98.6% | 90% | +3.3% | 0.34 | fail |
| 2 | fiat-backed only | 7 | 6 | -11.2% | +2.0% | -91.6% | 86% | -11.5% | 0.67 | too few dips, no verdict |
| 3 | top 3 by size | 2 | 2 | -46.4% | -46.4% | -96.1% | 50% | -46.6% | 0.75 | too few dips, no verdict |
| 4 | all coins, < $0.95 | 20 | 17 | +7.7% | +4.9% | -98.6% | 70% | +7.2% | 0.38 | fail |
| 5 | buy every panic, hold 30 days | 45 | 29 | +6.0% | +1.7% | -98.9% | 76% | +5.7% | 0.28 | fail |

- **Per locked dollar-year** (money is tied up only about 21 days a dip on average): test 1 earned +60% a
  dollar-year against T-bills' 3.4% (95% interval of the excess: -149% to +407%); test 4 +52%; test 5 +74%. Same P as
  above: with equal $2,000 stakes the two measures always agree in sign.
- **Those averages rest on three bad prints** (exploratory, found after the scored run, `extra.py`): FRAX "at
  $0.556" on Jan 2, 2025 (+71%) and IUSD "at $0.244" on Jan 4, 2026 (+279%), each a single DefiLlama day with no
  second source, at $1 the day before and the day after; and PUSD "at $0.008" on Apr 23, 2026, $1 the day before,
  whose price then stopped at $0.032 (+215% on paper, on a coin no one could have sold). Without them:
  **test 1: 55 dips, -6.6% a dip (-$7,263 on $110,000); test 4: 17 dips, -24.2%; test 5: 42 dips, -7.0%.**
  The frozen verdicts (fail) don't change either way.
- **Random calm days (null 2):** buying the same coins on calm days and holding as long lost on average (-5.8% for
  test 1), because calm-day buyers also sat through the later collapses. The rule beat that in every draw. That only
  says "buying after a dip beat buying before one"; it does not beat T-bills.
- **Fit years (2018-2021), what someone saw in January 2022:** test 1 had 34 dips, average +4.8%, worst -8.4%, 94%
  wins. The fiat-only and top-3 tests won every time (USDT in Jan 2018, Oct 2018 and Apr 2019: +1.1% to +2.8%).
  Nothing died. A rule judged on those years would have looked safe.

### Sensitivities (test 1, scored years; no verdicts)

| Version | Dips | Average | Median | Worst |
|---|---|---|---|---|
| as frozen | 58 | +3.5% | +2.3% | -98.6% |
| 30-day time limit | 59 | +4.0% | +2.2% | -98.9% |
| 365-day time limit | 58 | +2.6% | +2.3% | -100% |
| costs doubled | 58 | +1.1% | +1.6% | -98.8% |
| coins that stopped trading set to $0 | 58 | -1.9% | +2.2% | -100% |
| notable from 50 million tokens | 119 | +2.8% | +2.3% | -98.6% |
| only coins of 500 million tokens or more | 19 | -8.2% | +2.3% | -98.6% |
| only dips confirmed by a second price source | 5 | -17.1% | +2.7% | -96.1% |
| checked every hour on Binance (7 trades) | 7 | -8.2% | +1.5% | -76.3% |

Every version that drops doubtful data, or keeps to bigger coins, is negative. The hourly Binance version caught
dips the daily check missed (USDC bought at $0.921 on Mar 11, 2023: +6.8%; USDe at $0.94 during Binance's Oct 10,
2025 crash: +5.2% in one hour; FDUSD on Apr 2, 2025: +2.5%) and lost 76% on UST.

## Every dip (scored years, test 1)

"Lowest" = the lowest daily price in the 90 days after buying. "Back" = days until the first daily price at or above
$0.995 ("never" = not by Nov 30, 2026). The fit-year dips and every test's result per dip are in `TABLES.md`
section 5.

| Coin | Type | Bought (00:00 UTC) | At | Lowest (90 d) | Back (days) | Net |
|---|---|---|---|---|---|---|
| USDN | algorithmic | 2022-01-22 | 0.973 | 0.787 | 4 | +2.8% |
| ALUSD | crypto | 2022-01-28 | 0.969 | 0.969 | 1 | +2.5% |
| USDX | crypto | 2022-01-29 | 0.965 | 0.953 | 28 | +2.4% |
| USDN | algorithmic | 2022-02-22 | 0.978 | 0.787 | 3 | +1.8% |
| USDN | algorithmic | 2022-03-29 | 0.971 | 0.787 | 1 | +2.1% |
| USDN | algorithmic | 2022-04-03 | 0.967 | 0.787 | 84 | +2.3% |
| SUSD | crypto | 2022-05-02 | 0.973 | 0.968 | 7 | +1.6% |
| UST (USTC) | algorithmic | 2022-05-10 | 0.754 | 0.006 | never | -96.1% |
| SUSD | crypto | 2022-05-12 | 0.979 | 0.979 | 1 | +5.0% |
| ALUSD | crypto | 2022-06-14 | 0.977 | 0.977 | 1 | +1.8% |
| USDD | crypto | 2022-06-16 | 0.979 | 0.959 | 23 | +1.2% |
| HUSD | fiat | 2022-08-18 | 0.961 | 0.087 | 1 | +2.9% |
| HUSD | fiat | 2022-10-11 | 0.980 | 0.078 | never | -91.6% |
| USDD | crypto | 2022-11-11 | 0.975 | 0.972 | 83 | +1.4% |
| DAI | crypto | 2023-03-12 | 0.963 | 0.963 | 1 | +2.7% |
| FRAX | algorithmic | 2023-03-12 | 0.960 | 0.960 | 2 | +3.2% |
| GUSD | fiat | 2023-03-12 | 0.973 | 0.973 | 1 | +2.7% |
| MIM | crypto | 2023-03-12 | 0.963 | 0.963 | 2 | +3.4% |
| USDC | fiat | 2023-03-12 | 0.961 | 0.961 | 2 | +3.3% |
| USDD | crypto | 2023-03-12 | 0.969 | 0.969 | 4 | +2.4% |
| MIM | crypto | 2023-07-11 | 0.975 | 0.966 | 2 | +1.6% |
| USDD | crypto | 2024-01-01 | 0.980 | 0.980 | 16 | +1.3% |
| TUSD | fiat | 2024-02-17 | 0.977 | 0.964 | 13 | +2.0% |
| USDD | crypto | 2024-04-18 | 0.970 | 0.970 | 16 | +2.3% |
| USDS | crypto | 2024-10-01 | 0.960 | 0.960 | 9 | +3.8% |
| USDS | crypto | 2024-11-17 | 0.980 | 0.980 | 1 | +1.8% |
| GHO | crypto | 2024-12-17 | 0.899 | 0.808 | 11 | +9.6% |
| DOLA | crypto | 2024-12-18 | 0.975 | 0.975 | 10 | +1.5% |
| FRAX (likely bad print) | algorithmic | 2025-01-02 | 0.556 | 0.556 | 1 | +71.0% |
| DOLA | crypto | 2025-01-15 | 0.978 | 0.978 | 7 | +2.4% |
| USDz | fiat | 2025-01-25 | 0.980 | 0.917 | 6 | +1.2% |
| USDz | fiat | 2025-07-26 | 0.970 | 0.970 | 171 | +1.3% (sold at 90 days) |
| DEUSD | crypto | 2025-11-06 | 0.010 | 0.001 | never | -87.6% |
| USDX | crypto | 2025-11-06 | 0.729 | 0.012 | never | -98.6% |
| USDai | crypto | 2025-12-16 | 0.973 | 0.973 | 1 | +2.6% |
| IUSD (likely bad print) | crypto | 2026-01-04 | 0.244 | 0.244 | 1 | +279.4% |
| FRAX | algorithmic | 2026-01-31 | 0.967 | 0.967 | 2 | +2.4% |
| CUSD | crypto | 2026-02-01 | 0.975 | 0.965 | 2 | +2.2% |
| CUSD | crypto | 2026-02-10 | 0.969 | 0.965 | 5 | +2.7% |
| CUSD | crypto | 2026-02-25 | 0.979 | 0.965 | 2 | +2.8% |
| satUSD | crypto | 2026-02-25 | 0.947 | 0.947 | 2 | +4.3% |
| pmUSD | crypto | 2026-03-01 | 0.975 | 0.705 | 2 | +4.2% |
| CUSD | crypto | 2026-03-04 | 0.972 | 0.972 | 1 | +3.7% |
| satUSD | crypto | 2026-03-04 | 0.967 | 0.967 | 4 | +2.3% |
| pmUSD | crypto | 2026-03-06 | 0.977 | 0.705 | 1 | +2.0% |
| CUSD | crypto | 2026-03-10 | 0.972 | 0.972 | 1 | +2.1% |
| pmUSD | crypto | 2026-03-10 | 0.976 | 0.662 | 4 | +1.4% |
| CUSD | crypto | 2026-03-17 | 0.976 | 0.976 | 1 | +3.6% |
| PUSD | crypto | 2026-03-20 | 0.935 | 0.008 | 19 | +5.4% |
| USR | crypto | 2026-03-22 | 0.375 | 0.102 | never | -62.9% |
| CUSD | crypto | 2026-03-23 | 0.980 | 0.980 | 1 | +1.7% |
| FRAX | algorithmic | 2026-03-29 | 0.971 | 0.971 | 17 | +1.8% |
| pmUSD | crypto | 2026-04-08 | 0.977 | 0.647 | 4 | +1.6% |
| PUSD (likely bad print) | crypto | 2026-04-23 | 0.008 | 0.008 | never | +214.9% |
| pmUSD | crypto | 2026-05-03 | 0.977 | 0.313 | never | -54.9% |
| apxUSD | crypto | 2026-06-03 | 0.936 | 0.746 | 160 | +0.8% (sold at 90 days) |
| satUSD | crypto | 2026-09-20 | 0.931 | 0.931 | 5 | +5.8% |
| apxUSD | crypto | 2026-11-18 | 0.959 | 0.931 | not yet | +0.9% (still open) |

**How few events, plainly:** 58 dips, but only **33 separate episodes**, and most are small DeFi coins (100-700
million tokens). The big, famous coins gave very few: among coins with at least 1 billion tokens, just 5 dips in
5 years (USDC, DAI and FRAX in March 2023 and TUSD in Feb 2024, all +2-3%; UST in May 2022, -96%). The fiat-only test
had 7 dips, the top-3 test 2.

**Average and worst:** average +3.5% (or -6.6% without the bad prints); median +2.3%; worst -98.6% (USDX).

**Missed by the daily check:** dips that were over within a day never showed at 00:00 UTC: FDUSD (Apr 2, 2025; low
$0.873 on Binance), USDe (Binance only, Oct 10, 2025; low $0.65), USDT itself (May 12, 2022: $0.91 on Bitstamp, $0.94
on Coinbase, back within 8 hours). The hourly version above shows what catching them would have been worth.

## Depth: how much $2,000 could have bought

For the big coins, depth was never the problem. On USDC's worst hour (Mar 11, 2023, 14:00 UTC, $0.882 against USDT)
Binance traded **$99 million** of USDC, about 50,000 tickets of $2,000; on the day the daily rule bought (Mar 12),
**$1.0 billion**. On UST's first buying day (May 10, 2022) Binance traded **$2.5 billion** of UST. TUSD's Feb 2024
dip: $10 million on the buying day (about 5,000 tickets). Most of the other dips were in coins that trade only on
on-chain exchanges, where no free volume history exists (depth unknown; a $2,000 swap in a thin pool can move the
price by itself, and Ethereum fees in a panic can cost roughly $5-$100 a swap). The dips the daily check missed were
deep in dollars too: on Binance, FDUSD's worst hour (Apr 2, 2025, $0.873) traded $557 million and USDe's (Oct 10,
2025, $0.65) $356 million.

## The big events in more than one source (checked before scoring)

| Event | Source | Lowest | When (UTC) | Back at $0.995 |
|---|---|---|---|---|
| USDC, Mar 2023 | Binance USDC/USDT x USDT's dollar price | 0.888 | Mar 11, 14:00 | Mar 13, 01:00 |
| | Kraken USDC/USD (all trades) | 0.874 | Mar 11, 07:00 | Mar 13, 02:00 |
| | Bitstamp USDC/USD | 0.805 | Mar 11, 07:00 | Mar 13, 00:00 |
| | Curve 3pool (USDC in USDT, in dollars) | 0.827 | Mar 11, 08:00 | Mar 13, 02:00 |
| | DefiLlama daily (00:00) | 0.961 | Mar 12 | Mar 14 |
| DAI, Mar 2023 | Coinbase DAI-USD | 0.858 | Mar 11, 07:00 | Mar 13, 01:00 |
| | Curve 3pool | 0.832 | Mar 11, 08:00 | Mar 13, 02:00 |
| UST, May 2022 | Binance UST/USDT x USDT's dollar price | 0.225 | May 11, 07:00 | never |
| | Coinbase UST-USD | 0.050 | May 13, 01:00 | never |
| | DefiLlama daily | 0.061 (May 21) | | never |
| USDT, May 2022 | Bitstamp USDT/USD | 0.910 | May 12, 07:00 | May 12, 15:00 |
| | Coinbase USDT-USD | 0.941 | May 12, 07:00 | May 12, 14:00 |

The sources agree on timing and shape; the depth of the low depends on the venue ($0.80-$0.89 for USDC). A
once-a-day buyer gets a much shallower price than the famous lows.

## What separated the dips that recovered from the ones that died

By DefiLlama's label (all 92 dips, 2018-2026): fiat-backed 15 dips, 13 back within 90 days; crypto-backed 56, 47
back; algorithmic 21, 20 back. **The label did not separate them well**: a fiat-backed coin died (HUSD) and the
"algorithmic" ones mostly recovered, except the largest (UST). What the record shows instead:

- **Recovered:** the issuer kept paying $1 a coin and the backing was intact or soon made whole. USDC (Mar 2023): $3.3
  billion of its reserves were stuck at Silicon Valley Bank; the US government guaranteed all SVB deposits on Sunday
  Mar 12 and Circle's redemptions ran normally on Monday. DAI, FRAX, GUSD and others fell with USDC because they held
  USDC, and came back with it. USDT (2018, 2022): Tether kept redeeming. TUSD (2024) and FDUSD (2025): the issuers
  kept processing redemptions and the price came back.
- **Died:** the backing was the issuer's own token, or it was lost. UST was backed by LUNA, which the redemptions
  printed into worthlessness. USDX and deUSD collapsed in early Nov 2025 after losses in the trading strategies
  behind them came out (deUSD through Stream Finance). HUSD, labelled fiat-backed, dipped in Aug 2022, came back
  for a day, then from Oct 2022 never returned to $1 (DefiLlama's price fell below $0.10). In each case the price at
  the first dip ($0.75-$0.98) did not reveal what would happen.
- **Redemption for a small buyer:** a $700-$2,000 holder cannot redeem with most issuers (Tether: verified accounts,
  $100,000 minimum, 0.1% fee; Circle: business accounts via Circle Mint; Paxos and First Digital: institutional).
  DAI can be swapped 1:1 for USDC on-chain through Maker's PSM while it has USDC. In a panic, exchanges can also pause
  (Coinbase paused USDC-to-dollar conversion over the Mar 11-12, 2023 weekend). The rule only ever sells on a market.

## Against the alternatives (Jan 2022 - Nov 2026)

| Option | Result |
|---|---|
| T-bills | 3.95% a year on average; $2,000 became **$2,429** |
| Lending USDC on Aave (main Ethereum pool) | about 4.7% a year (Feb 2023 - Nov 2026), with smart-contract risk |
| Holding BTC | $2,000 became **$2,594** (+5.4% a year), with large falls on the way |
| Holding SOL | $2,000 became **$839** (-16% a year) |
| Staking SOL | about 5% a year in more SOL; SOL's own price drove the result |
| The memecoin rule | about -5% a trade |
| This rule, as frozen | +3.5% a dip (58 dips; P 0.34) |
| This rule without the 3 bad prints | **-6.6% a dip** |

## What it would take in practice ($700-$2,000, any country)

- Watching about 95 coins once a day; about **12 signals a year**, mostly small DeFi coins that trade only on
  on-chain exchanges (a self-custody wallet, swap fees, roughly $5-$100 of Ethereum fees a swap in a panic). Only 3
  of the 58 scored dips were in coins Binance listed (USDC, TUSD, UST); 2 more had a US-exchange market (DAI, GUSD).
- With $2,000 a dip: a typical win is about $45; a death costs $1,100-$1,970. One death in ten dips erases the year.
- Exchange access, withdrawal pauses and local rules on stablecoins vary by country; none of that was modelled.
- Nothing passed, so no forward paper watcher is proposed.

## Honesty

- **Tests:** 5 frozen tests, k = 5, bar P < 0.01. 2 had too few dips for a verdict; 3 failed. Sensitivities and the
  exploratory looks are reported without verdicts.
- **Prior knowledge:** the famous outcomes (USDC recovered in days; UST died) were known before the plan. The rules
  were frozen so they could not be tuned to them; the scored years are not unseen in the way a forward test is.
- **What was seen when (UTC, Nov 30):** 20:32 plan committed before any price; 20:34-21:00 downloads, then coverage
  and source-agreement checks (aggregates only), with amendments for three data problems (USDT's 2018 supply count,
  zero-volume candles, the renamed FRAX pair); 21:05 the event list frozen (entry days only) and committed; 21:24
  the big-event cross-checks (USDC, DAI, UST, USDT prices read) committed; 21:25 the single scored run (one earlier
  start crashed in the depth step before printing anything); 21:27 the exploratory `extra.py`, after the results.
- **The bad-print filter was invented after seeing the results.** It only makes the picture worse for the rule, and
  it also drops one real collapse (deUSD, -88%), which is why the plain numbers without the three bad prints are given
  in the answer instead.

## Limits

- **Single-source prices:** 53 of the 58 scored dips had only DefiLlama's daily price on the buying day. DefiLlama's
  daily stamp is not always a 00:00 snapshot (on May 9, 2022 it showed UST at $0.754, the next day's price, while
  exchanges were at $0.995). Bad prints exist (three found), and for dead coins the supply count can stay frozen
  (HUSD, PUSD), so a dead coin can still look "notable".
- **Coverage:** DefiLlama's price history starts Dec 30, 2020. For 2018-2020 only coins with a Binance or Kraken
  market (USDT, USDC, USDP, TUSD, BUSD, DAI, sUSD) are covered. Coins that died before DefiLlama listed them (IRON,
  ESD, BAC in 2020-21) and 9 notable coins with no free price history (M, flexUSD and others) are missing; most of
  those were failures, so the missing data flatters the rule.
- **Daily checking** misses the deepest intraday prices (USDC at $0.80-$0.89, FDUSD, USDe, USDT in May 2022).
  The hourly Binance version covers only coins Binance lists (7 trades).
- **Costs** exclude on-chain network fees and pool slippage for $2,000 swaps in thin pools; the slippage rule is an
  estimate. Coins that stopped trading are valued at their last price (the "set to $0" stress is reported).
- **Labels** are DefiLlama's today (USDD launched as "algorithmic" in 2022 and is labelled crypto-backed now).
- **Dependence:** dips cluster (March 2023: 6 coins in one episode); the bootstrap resamples 33 episodes, still few.
- USDT's 2018-2020 dollar price (Kraken) has no overlapping second USD source to check it against.

## Sources (all public and keyless)

- DefiLlama stablecoins: list https://stablecoins.llama.fi/stablecoins, daily prices
  https://stablecoins.llama.fi/stablecoinprices, supply https://stablecoins.llama.fi/stablecoincharts/all?stablecoin=ID
- Binance hourly klines: https://data.binance.vision (spot, 1h, USDCUSDT, PAXUSDT, USDPUSDT, TUSDUSDT, BUSDUSDT,
  DAIUSDT, SUSDUSDT, FDUSDUSDT, USTUSDT, USTBUSD, USTCUSDT, USTCBUSD, USDEUSDT, USD1USDT, RLUSDUSDT, XUSDUSDT,
  USDTUSD, USDCUSD; FRAXUSDT and USDSUSDT downloaded but not used)
- Kraken public trades: https://api.kraken.com/0/public/Trades (USDT/USD 2018-2020; USDC/USD Mar 2023)
- Bitstamp OHLC: https://www.bitstamp.net/api/v2/ohlc/{usdtusd,usdcusd,pyusdusd}/
- Coinbase Exchange candles: https://api.exchange.coinbase.com/products/{UST-USD,USDT-USD,DAI-USD,...}/candles
- Curve prices API: https://prices.curve.finance/v1/ohlc/ethereum/ (3pool, Mar 2023)
- T-bills: Yahoo ^IRX, https://query1.finance.yahoo.com/v8/finance/chart/%5EIRX
- Aave USDC rates: https://yields.llama.fi/pools and https://yields.llama.fi/chart/{pool}
- BTC and SOL: Coinbase BTC-USD and SOL-USD daily candles
- Background: Circle on SVB, https://www.circle.com/blog/an-update-on-usdc-and-silicon-valley-bank; Tether's fees and
  minimums, https://tether.to/en/fees/; Circle Mint, https://www.circle.com/circle-mint; NYDFS on Paxos and BUSD,
  https://www.dfs.ny.gov/consumers/alerts/Paxos_and_Binance; Terra/UST, https://en.wikipedia.org/wiki/Terra_(blockchain)
- Not used: CoinGecko's history (needs a key since 2024: HTTP 401).

## Files and how to rerun

All in `research/quant/round8/depegs/`:

| File | What |
|---|---|
| `PLAN.md` | the plan and the Amendments table |
| `fetch.py` | downloads everything into a scratch folder (about 50 minutes at one request a second) |
| `common.py` | loaders, the daily price panel, the rule, the bootstrap |
| `selftest.py` | checks of the rule on made-up prices |
| `checks.py`, `checks.json` | coverage, source agreement (A) and the big events in several sources (B) |
| `events.py`, `events_frozen.csv`, `glitch_skipped.json`, `windows.json` | the frozen event list and the hourly windows to download |
| `score.py`, `results.json` | the single scored run |
| `extra.py`, `extra.json` | exploratory looks after the scored run |
| `report.py`, `TABLES.md` | all tables |

```
R=/path/to/scratch/r8depegs        # raw downloads, outside the repo
cd research/quant/round8/depegs
python -I fetch.py $R llama yahoo yields coinbase bitstamp supply binance kraken
export DEPEG_RAW=$R
python -I checks.py A
python -I selftest.py
python -I events.py
python -I fetch.py $R windows
python -I checks.py B
nice -n 10 python -I score.py
python -I extra.py
python -I report.py
```

The raw downloads (about 150 MB) were deleted at the end. DefiLlama's history can be revised, so a rerun may differ
slightly.
