# Beyond memecoins: what a Canadian retail account could run, tested (Oct 26)

The owner's goal is profitable trading in general, not only pump.fun coins. This page looks for edges with a
mechanism (who is on the other side, and why they pay) that a Canadian retail trader could run automatically with
1-10 SOL, and tests the candidates on real data the same way every time: the rule chosen and frozen on an earlier
period, then read once on a later one, at retail costs, with 95% intervals from resampling whole calendar weeks.

Account size: SOL was US$101 on Oct 26 (Binance, Kraken, Coinbase and Jupiter agreed within 0.2%), so 1-10 SOL is
about US$100-1,000, not the US$150-1,500 the brief assumed. Dollar figures below are for US$1,000.

## Short version

- **The bar is USDC lending:** ~5.6% a year on Jupiter Lend (DefiLlama, Oct 26), about US$4.7 a month on US$1,000,
  with no market exposure (smart-contract risk only). Nothing here beats it by a margin the data can show.
- **One clean, held-out EDGE, and it is tiny:** swap USDC for USDT (or back) when USDCUSDT strays 3 bps from its
  week's median, swap back when it returns. +1.42 bps a trade [+1.05, +1.80] on Jan 2024 - Sep 2026, +0.91 an hour
  late, ~9.5 trades a month: **about US$1.4 a month**. It survives the multiple-testing adjustment; a "where to park
  idle stablecoins" rule, not a strategy.
- **The best lead is the same rule on Solana's thinner stablecoins (USD1, USDG)**, out of sample on pool prices:
  ~+8 bps a trade if a bot acts within 5-30 minutes, **~US$7-9 a month**, no market exposure; nothing for an hourly
  bot, and 78-85% of it from 5 weeks. Registered as forward test F2 (a minute-by-minute Jupiter watcher, paper).
- **Other leads, none proven:** the Coinbase premium (+0.44% a trade beyond holding, interval spans 0; F1); trend
  timing (+19.5% a year beyond its exposure, interval spans 0; drawdowns a fifth to a half smaller); JLP (+15.8% a year
  beyond its basket, interval spans 0; 99% of it from 5 weeks; -45% drawdown).
- **Clean NOs:** a stale Jupiter price after exchange moves (Jupiter's SOL quote sits within ~1 bp of Binance; the
  one TEST pass, +2.65 bps, failed its registered replication at -1.10 bps), time of day / day of week,
  funding-rate extremes, LST discounts (every LST sits inside its redemption fee).

## What the venues cost at this size (checked Oct 26)

| Venue | Cost | Source |
|---|---|---|
| Kraken spot, entry tier ($0+ 30-day volume) | 0.40% maker / 0.80% taker; $2.5K+: 0.30% / 0.60%; stablecoin pairs 0.20% | REPORTED: kraken.com/features/fee-schedule, fetched Oct 26 |
| Coinbase Advanced, entry tier | Public figures conflict: 0.40/0.60, 0.60/1.20 ("Intro 1"), and US 0.50/0.90 since Sep 16, 2026; Canada not stated | REPORTED (securities.io, NerdWallet, brokerchooser); check the in-app fee page |
| Jupiter, SOL/USDC at 5 SOL / US$500 | ~0.5 bp round trip (a random buy-then-sell 10 s later: -0.50 bps) + ~0.0001 SOL a transaction | VERIFIED: research/beyond_recorder.py, Oct 26 |
| Jupiter, cbBTC / WBTC / wETH at US$300-1,000 | -3 to +1 bps round trip (quotes 2.5 s apart) | VERIFIED: one-off quotes, Oct 26 |
| Jupiter, USDT / PYUSD / USDG / USD1 / USDS / USDe against USDC at US$1,000 | 0.02-0.9 bps round trip | VERIFIED: recorder sweeps |
| Jupiter, JLP at US$1,000 | 3 bps round trip | VERIFIED: research/jlp_basket_study.py --quote |
| Jupiter, 12 LSTs at 10 SOL | under 1 bp round trip for JitoSOL, mSOL, jupSOL, bSOL, PSOL; 2-41 bps for the rest | VERIFIED: recorder sweeps |
| LST redemption (stake-account withdrawal) | 0.10% most SPL pools; JSOL 0.38%; Marinade's delayed unstake 0.20% | VERIFIED on-chain (pool accounts; Marinade's state, 2,000 bp-cents) |

On Jupiter a round trip in SOL, wrapped BTC/ETH or the big stablecoins costs a few bps or less, 20-100x less than
Kraken's or Coinbase's entry tiers. **Every rule here that trades more than a few times a year only makes sense on
Jupiter**, which limits the owner to SOL, wrapped BTC/ETH and Solana tokens. Kraken offers no derivatives or margin
to Canadian residents (REVIEW_OCT15.md); nothing here shorts.

## The ranked table

Ranked by what the evidence supports at this size, not by the point estimate. Net a trade is the held-out estimate at
the primary cost (Jupiter); "a month" is at US$1,000 (three-coin rules: US$333 a coin). Evidence: A = held-out EDGE
that survives the adjustment for multiple tests; B = held out and consistent in sign, but fragile (interval spans 0,
or a few weeks carry it, or prices not proven fillable); C = no edge, or an artefact.

| # | Candidate (script) | Held-out verdict | Net a trade | A month at US$1,000 | Evidence; best-5-weeks share | Capacity | Build |
|---|---|---|---|---|---|---|---|
| 1 | Solana stablecoin dislocations: the rule of #2 on USD1, USDG, PYUSD vs USDC, acted on within minutes (stablecoin_minutes_check.py) | out of sample, deciding nothing; F2 registered | +8.0 bps [+3.5, +13.5] at 5 min late (+16.7 on time, +7.0 at 30 min) | +US$8.5 (5 min late) | B: one pool's trade prices, 6 months; 78% from 5 weeks | US$1,000 fits (entry hours traded US$1,000+), little more | M: a minute-by-minute Jupiter watcher (beyond_recorder.py --stables), then a swap |
| 2 | USDC/USDT rotation: 3 bps from the 7-day median, back to it (stablecoin_reversion_study.py) | EDGE | +1.42 bps [+1.05, +1.80] | +US$1.4 | A; 32%. Break-even at 2.4 bps a round trip; 2026 alone +0.59 [-0.36, +1.38] | Far beyond the account | S: an hourly check, a swap |
| 3 | Coinbase premium: 6 h premium over its 30-day 80th percentile, hold 72 h, SOL/BTC/ETH (coinbase_premium_study.py) | DRIFT | +0.76% [+0.10, +1.38]; beyond holding +0.44% [-0.13, +0.98] | +US$25 beyond holding (-US$7 to +US$55) | B: positive beyond holding in 5 of 6 years, never significant alone; 47% | Large at this size | S: two public candle feeds, Jupiter swaps |
| 4 | Trend timing: hold while above the 50-day average, SOL/BTC/ETH (trend_study.py) | NO EDGE | alpha +19.5% a year [-11.0, +49.9] | +US$16 (-US$9 to +US$42), on top of ~half the market's moves | B: all 7 versions positive on TEST, none significant; 95% | Large | S: a daily check, 15-24 switches a year |
| 5 | JLP, held (jlp_basket_study.py) | NO EDGE | +15.8% a year beyond its basket [-10.3, +41.9] | +US$13 (-US$9 to +US$35), on top of ~0.4-0.6 SOL beta | B/C: 99%; -45% worst drawdown | Large | XS: one swap |
| 6 | DEX/CEX lead-lag on SOL: after a 5 bp move on Binance in 30 s, trade SOL on Jupiter its way for 120 s (dex_cex_leadlag_study.py) | EDGE on TEST, NOT REPLICATED | TEST +2.65 bps [+0.10, +5.35]; replication -1.10 [-3.18, +0.68]; both +0.70 [-1.01, +2.43] | ~0 | C: Jupiter within ~1 bp of Binance, nothing left to catch up after 30 s; the pick of 27 on one window | - | - |
| 7 | Day of week / hour of day, SOL/BTC/ETH (seasonality_study.py) | NO EDGE | +0.46% [-0.11, +1.03]; beyond holding +0.36% [-0.17, +0.91] | noise | C: 4 of 134 versions positive on TRAIN; 83% | - | - |
| 8 | Funding extremes: buy spot when shorts pay (funding_signal_study.py) | NO EDGE | -0.80% [-3.05, +1.46] | negative | C: strong on 2020-23, gone since | - | - |
| 9 | LST discount: buy below value x (1 - fee), redeem (lst_discount_study.py) | EDGE as registered, an artefact | +17.7 bps on 7 candle prints; none could fill 10 SOL | ~0 | C: live, every LST inside its fee band | US$0-140 at those prices | - |

Not tested, feasibility and published evidence only (REPORTED; research/EXTERNAL_STRATEGIES.md's sources):

| Candidate | Why not |
|---|---|
| Token unlocks | The documented effect is a decline before large unlocks (Keyrock, 16,000 unlocks): only a short sale captures it, and the owner can't short. No free unlock schedule here (DefiLlama's emissions API answers HTTP 402, paid). A long-only "after the unlock" rule has no published support. |
| Exchange-listing announcements | The jump comes seconds to minutes after an Upbit/Coinbase/Binance post, taken by bots on the announcement feeds; the later drift is negative ("repriced since 2023", The TIE). A retail bot is late by construction. |
| ETF / index rebalance dates | Crypto index funds are small next to spot volume; US ETF flows clear through Coinbase Prime, which #3 (the premium) and #7 (US-hours windows) already test. |
| Kraken-Coinbase or CEX-DEX arbitrage | 0.8-1.6% a round trip at the entry tiers against spreads of a few bps, and inventory on two venues. |
| Market making on Kraken/Coinbase | A 0.40% maker fee against a ~1 bp SOL/USD spread. |
| Spot/futures carry | Excluded (Kraken offers no derivatives to Canadians). |
| The 12% drop rule (#342) | Excluded; its forward window runs from Oct 23 and wasn't read. |

## Each candidate in a paragraph

**1. Solana stablecoin dislocations.** Who pays: a holder of a thinly traded stablecoin (USD1, USDG) who sells it in a
hurry; the issuers' mint-and-redeem arbitrage is slower on these than on USDC/USDT. The rule frozen in #2, unchanged,
on the deepest USDC pool of each (GeckoTerminal hourly candles, Mar - Oct 2026; out of sample for these coins): USDG
39 trades +28 bps [+18, +42], USD1 69 trades +13 bps [+7, +21], PYUSD 8 trades. A USDC holder can take both kinds (buy
the coin when cheap: USDG 25 trades +26 bps, USD1 41 trades +15 bps). The catch: GeckoTerminal's hourly open is the
previous close, so each trade bought at the signal hour's last trade; filled an hour later on both legs, nothing. With
the rule's own exit and only the entry late (minute candles): one US$1,000 balance, 73 trades, +16.7 bps on time,
+13.7 a minute late, +8.0 [+3.5, +13.5] 5 minutes late, +7.0 [+2.2, +13.5] 30 minutes late, 78% of it from the best 5
weeks; USD1's dislocations last tens of minutes, USDG's halve in 5, PYUSD's are gone in 5. Jupiter's quoted mid
matched these pools' candles within 1.2 bps in 22 sweeps over 8 calm hours on Oct 26; the dislocated hours themselves
aren't checked against Jupiter. Risk taken: buying a coin that is cheap because holders doubt its issuer (USD1: World
Liberty Financial; USDG: Paxos). A lead worth a paper watcher (F2), with ~US$8 a month at stake.

**2. USDC/USDT rotation.** Who pays: a seller of USDC or USDT who needs the other one now; arbitrage by the issuers'
direct customers pulls the price back over hours to days. Binance's USDCUSDT 1-hour candles, Dec 2018 - Sep 2026
(Solana's pools track it: Jupiter paid 1,001.105 USDT for 1,000 USDC while Binance showed 1.00110-1.00111). TRAIN
(2018-2023): all 16 versions positive with intervals above 0, helped by 2019's swings and the March 2023 USDC depeg.
TEST, frozen: 314 trades, 79% won, median hold 22 h, +1.42 bps [+1.05, +1.80]; Bonferroni for the 9 TEST reads in this
round [+0.90, +2.00]; an hour late +0.91 [+0.57, +1.27], two hours +0.75. Cautions: Binance's tick was 1 bp until
2025, so up to ~1 bp of the 2.42 bps gross may be bid-ask bounce in last-trade prices (2026, with a 0.1 bp tick, is
~1.6 bps gross); at 5 bps a round trip it loses; 2026 is weaker. Real, and worth about a dollar a month.

**3. Coinbase premium.** Who pays: slow, price-insensitive US flow (ETF creations through Coinbase Prime, US retail)
that lifts Coinbase's price above Binance's while it lasts. Coinbase and Binance 1-hour candles, Jun 2021 - Sep 2026;
premium = Coinbase coin-USD / (Binance coinUSDT x Coinbase USDT-USD) - 1. TRAIN: no version's excess interval above 0;
pick W 6 h, Q 80, hold 72 h. TEST: 557 trades, net +0.76% [+0.10, +1.38], excess +0.44% [-0.13, +0.98]: DRIFT (the
market's rise clears zero, the timing doesn't). After the verdict: all 12 versions positive on TEST; by year +0.30,
+0.00, +0.71, +0.71, +0.44, +0.15 (each year's interval spans 0); not momentum in disguise (a momentum twin earns
-0.05% beyond holding); 1-3 h late changes nothing; at Kraken's maker fee -0.26%. Registered below (F1).

**4. Trend timing.** Who pays: late buyers in a rise and late sellers in a crash (published time-series momentum).
TRAIN: 3 of 7 versions with intervals above 0; pick SMA 50. TEST: +19.5% a year beyond its fixed exposure [-11.0,
+49.9]; BTC +17%, ETH +40%, SOL +1.5% a year; 95% of the alpha in 5 weeks (crashes sat out). What it did reliably:
worst drawdowns -59% / -26% / -37% against holding's -76% / -53% / -68%, at similar or better total returns. A safer
way to hold SOL/BTC/ETH if the owner wants them; not shown to beat holding.

**5. JLP.** Who pays: Jupiter's leveraged perps traders (fees, borrow, and their net losses). TRAIN (2024): alpha +17
bps a day with low betas (traders' net longs offset the pool's holdings; JLP +132% vs SOL +78%). TEST with the frozen
betas: +15.8% a year [-10.3, +41.9]; by quarter from +76% to -34% a year (the traders won Q4 2025 - Q1 2026); the best
5 of 92 weeks hold 99% of it; JLP +18% while SOL fell 35%, worst drawdown -45%. An investment with market risk the
owner can't hedge, not a trading edge.

**6. DEX/CEX lead-lag on SOL.** The hypothesis was a stale Jupiter price after Binance moves (the pool's liquidity
providers paying, as LVR). Recorded Oct 26 02:04-10:04 UTC: Binance and Coinbase books every second, Jupiter quotes
for 5 SOL every ~1.4 s. TRAIN (02:05-04:05): following the exchange did worse than a random round trip at short holds,
Jupiter had already moved; pick (of 27) L 30 s, 5 bps, hold 120 s, +1.29 [-1.32, +4.53]. TEST (04:05-07:05): 55
trades, +2.65 bps [+0.10, +5.35], EDGE as registered. But Jupiter's mid sits within ±0.9 bps of the exchange
(5th-95th), and after a 30 s move Jupiter's extra catch-up is nil (slope -0.002): the stale-price hypothesis is
rejected, and whatever the rule earned was SOL's own 2-minute momentum, on a quiet Monday morning. Registered before
reading, a replication on 07:05-10:04: 60 trades, -1.10 bps [-3.18, +0.68], NOT REPLICATED (a random round trip
+0.67); both windows together +0.70 [-1.01, +2.43]. NO: the TEST pass was the luck of one version in 27 on one window,
and the mechanism isn't there. Larger Solana tokens, 42 minutes each (descriptive): JUP's Jupiter price does lag,
catching up 41% of a 3 s Binance move over the next 10 s, but its round trip at US$500 is 3 bps, so only rare 8 bp+
3-second moves would pay; WIF's round trip is 41 bps.

**7. Seasonality.** 134 hour-of-day and day-of-week windows on SOL/BTC/ETH; only 4 positive beyond holding on
2020-2023, the best +0.13% [-0.58, +0.78]. TEST of the pick (Wednesday 00:00 UTC, 24 h): +0.46% [-0.11, +1.03], 83% of
the total in 5 weeks; TRAIN's next four picks -0.17% to -0.03% on TEST. Nothing on a clock.

**8. Funding extremes.** Who pays (claimed): crowded shorts forced to cover. Binance perpetual funding and spot, 2020
- Sep 2026. TRAIN's pick (funding <= -0.01% a print, hold 7 days): +2.92% [+0.30, +5.78] beyond holding on 2020-2023;
TEST: 67 trades, -0.80% [-3.05, +1.46], and every version's interval spans 0. A crash-era pattern that stopped.

**9. LST discounts.** Who pays: a holder who wants SOL now rather than after an epoch. Live (22 recorder sweeps, Oct
26), all 12 LSTs at 1 and 10 SOL sat inside [value x (1 - redemption fee), value]: buying and redeeming loses 0.9 to
38 bps after the fee (median sweep); JitoSOL is the closest (~10.1 bps under value against a 10 bps fee; mSOL ~16.6
against Marinade's 20). History (JitoSOL, Jito's daily pool value against the Orca pool's hourly candles, Mar - Oct
2026): the close sat 2.0 to 10.9 bps under value (5th-95th). The registered rule (buy 5 bps beyond the fee, one
position locked 72 h, the lock added before TEST) passed on TEST, +17.7 bps [+11.8, +23.0] on 7 buys in 6 weeks, but
every one of those hours traded US$0-140 in the pool, its close was a single small trade, and the next hour was back
inside the band: no 10 SOL fill existed. NO, as #345 found for JitoSOL alone: routers arbitrage the band.

## Multiple testing

Versions read on TRAIN (selection): seasonality 134, funding 12, stablecoin 16, LST 6 (3, then 3 under the capital
lock added before TEST), JLP 1, Coinbase premium 12, trend 7, lead-lag 27: **215**. Frozen picks read once on TEST:
**9**, plus the lead-lag replication registered before it was read. At 95%, about 0.45 false EDGEs are expected among
9 reads; three passed as registered (USDC/USDT, LST, lead-lag). The USDC/USDT pass keeps its interval above 0 at the
Bonferroni level for 9 reads ([+0.90, +2.00] bps); the LST pass failed its fill check; the lead-lag pass (lower bound
+0.10) would not survive Bonferroni, hence the replication, which it failed (-1.10 bps [-3.18, +0.68]). After-verdict
tables (other versions on TEST, by year, by coin, delays, the Solana-native coins, minute-level entry delays at 5
settings and 2 volume filters) decide nothing and are labelled so in each script.

## Forward tests, ready to commit

### F1. The Coinbase premium (paper; no recorder: the candles stay downloadable)

| | |
|---|---|
| Rule (frozen: research/coinbase_premium_study.py, FROZEN = (6, 80, 72)) | For SOL, BTC, ETH separately: premium(hour) = Coinbase coin-USD close / (Binance coinUSDT close x Coinbase USDT-USD close) - 1; P = its mean over the last 6 hourly values (at least 5 present); a signal at an hour's close when P > the 80th percentile of the previous 720 hourly premiums (500+ present); buy at the next hour's open (Binance's price), sell 72 h later; one position per coin; signals while in are skipped. |
| Data | Coinbase Exchange 1-hour candles (api.exchange.coinbase.com) and Binance spot 1-hour candles (data.binance.vision), downloaded after the window. |
| Costs | 0.10% a round trip (Jupiter; measured 2-3 bps for SOL, cbBTC, wETH at US$300-1,000 on Oct 26); Kraken's 0.80% maker shown beside it, deciding nothing. |
| Window | Entries from **2026-11-02 00:00 UTC**; exits inside the window. |
| Read once | At the later of 2028-11-01 (24 months) and 400 trades, with one futility look at 2027-11-01: if the excess mean is at or below 0 then, it stops and is parked. |
| Verdict | EDGE only if the mean net and the mean excess (gross minus the coin's mean 72-hour return over every hour of the same calendar month, minus costs) both have 95% intervals resampling whole calendar weeks above 0; otherwise NO EDGE. No change to the rule or its coins during the window. |
| Power, honestly | TEST's excess was +0.44%, half-width ~0.55% on 557 trades; 400 trades give ~0.65%, so an excess as large as TEST's would pass about a quarter of the time. The futility look is the informative part. |

### F2. The Solana stablecoin watcher (paper; needs the recorder running on the home PC)

| | |
|---|---|
| Rule (frozen in code: research/stablecoin_reversion_study.py, forward_f2) | A USDC account watching USD1, USDG, PYUSD and USDT. Every 60 s, Jupiter quotes each coin both ways at US$1,000: ask = USDC paid a coin, bid = USDC received a coin, mid = their mean. m = the median of the coin's first mid in each of the previous 168 hours (150+ needed). Buy the coin at a quote whose ask <= m x (1 - 3 bps); one position at a time across the coins, US$1,000; sell at the bid of the first later quote of that coin whose mid >= that moment's m, or the first after 14 days. Net = bid / ask - 1 - 0.5 bp (fees). |
| Data | research/beyond_recorder.py --stables (8 Jupiter quotes a minute, lite-api.jup.ag), from 2026-11-02 00:00 UTC; the first 7 days only build m. |
| Window | Entries from **2026-11-02 00:00 UTC** (in practice from ~Nov 9) to 2027-05-01. |
| Read once | `python research/stablecoin_reversion_study.py --forward data/beyond/stables_*.jsonl` at the later of 2027-03-01 and 40 closed trades, or on 2027-05-01 regardless; before then it prints only the trade count. AMENDED OCT 26, before any F2 data existed (registered-test audit, research/TEST_CALENDAR_OCT26.md bug 3): the reader keeps only the trades closed by that moment, so a later run gives the same verdict on the same trades. |
| Verdict | EDGE if 40+ trades and the mean net a trade has a 95% interval resampling whole calendar weeks above 0; NO EDGE otherwise. Beside it, deciding nothing: the same trades filled at the next minute's quote. A gap in the recording is a gap (no trades), not a reason to extend. |
| Power | The backtest's one-balance +8.0 bps at a 5-minute delay had a half-width of ~5 bps on 73 trades; ~45 trades by March give ~6.3 bps, so a true +8 passes about 70% of the time, a true +4 about a quarter of the time. |
| Checked | forward_f2 on a synthetic file (planted 10 bp dips every 2 days): 16 trades of +9.3 bps each, read as NO EDGE for too few trades, as written. |

Neither is worth real money yet: F1's best case is ~US$25 a month at US$1,000, F2's ~US$8, against ~US$4.7 from
lending the same dollars. The USDC/USDT rotation (#2) needs no forward test to be believed; at ~US$1.4 a month it
isn't worth building on its own (F2's watcher includes USDT).

## VERIFIED here vs REPORTED

VERIFIED (computed in this round from public data; scripts in research/): every TRAIN, TEST and replication number
above; the live Jupiter costs (SOL, cbBTC, WBTC, wETH, six stablecoins, JLP, 12 LSTs); Jupiter's SOL quote tracking
Binance within ~1 bp; every SPL stake pool's value and fees, and Marinade's mSOL price and delayed-unstake fee, from
their on-chain accounts; Jito's pool-value history matching the on-chain value (1.30822, Oct 26); the stablecoin tick
sizes; GeckoTerminal's open being the previous close; the minute-level entry delays; the JLP betas; the delay checks.

REPORTED (from others, not re-derived): Kraken's and Coinbase's fee schedules (Kraken's page fetched Oct 26;
Coinbase's figures conflict across sources); DefiLlama's lending and staking yields (USDC on Jupiter Lend 5.56%,
Kamino 4-8%; JitoSOL 4.8%); Jupiter's restricted-jurisdiction list (US, China, Singapore, sanctioned regions; Canada
not on it, per its terms page as summarised by a search); the published evidence on momentum, unlocks and listings
(EXTERNAL_STRATEGIES.md's sources); the mechanisms (who pays) are the standard explanations, not shown here.

Data used: data.binance.vision, data-api.binance.vision, api.exchange.coinbase.com, lite-api.jup.ag,
api.geckoterminal.com (180 days only on the free tier), coins.llama.fi, yields.llama.fi, kobe.mainnet.jito.network,
api.marinade.finance, the public Solana RPC. Raw data in data/beyond/ (gitignored). Shared helpers:
research/beyond_common.py; the live recorder: research/beyond_recorder.py (Oct 26 02:04 - 10:04 UTC).
