# Predictable mechanical flows beyond BOOST (Nov 6)

## In plain English

BOOST pays because a big buyer shows up at a known second, with a known amount, in a small pool: pump.fun's agent
buys 17.58 SOL of every graduated coin in ~29 buys over ~345 s. That is about a fifth of the SOL the coin graduated
with. Knowing it's coming, you buy first and sell into it. I looked across crypto for anything else like that, which
a 1-10 SOL bot run from Ontario could stand ahead of or trade against.

- **Nothing else comes close to BOOST.** Every other scheduled or rule-based flow I found has at least one of these
  problems. It is tiny next to what the token trades. It runs in small pieces all day, so there is no moment to stand
  ahead of. It is a seller, and profiting from it means short-selling, which the owner can't do (Kraken offers no
  derivatives to Canadians; Hyperliquid blocks Ontario). Or it is hidden until it happens.
- **Protocol buybacks are too small and too smooth.** PUMP's is ~US$0.5-1M a day against ~US$50M a day of DEX
  trading, spread through the day; RAY's, MPLX's and JUP's are smaller still, or paused. In those tokens' main pools I
  found no buyer with a regular rhythm.
- **Jupiter's public DCA orders have gone private.** Since July 2026 new DCA orders sit off-chain. All the old
  on-chain orders still running add up to ~US$3,100 a cycle, and the biggest is US$621 every 30 minutes into PYTH.
  Front-running a person's own order is also a sandwich in slow motion: not something to build.
- **Unlocks are public to the second but point the wrong way.** I counted 419,788 escrows on Jupiter's lock program.
  The documented effect is a fall before big unlocks of thin-float tokens, and only a short sale captures it. The
  cliffs on that program are almost all on dead tokens: of 480 past cliffs worth 1%+ of a token's supply, 5 tokens
  have US$100k+ of DEX liquidity today, each trading under US$500 a day.
- **Three cheap tests are worth registering, if the owner agrees.** None is likely to matter much; the bar is still
  USDC lending (~5.6% a year, ~US$4.7 a month on US$1,000).
  - **F3, forced sellers:** buy SOL on Jupiter a minute after an unusual burst of futures liquidations, sell an hour
    later. This is the one flow big enough to move SOL that the owner can trade against cheaply.
  - **F4, stablecoin mints on Solana:** buy SOL after the USDC + USDT supply on Solana jumps. The data is free since
    May 2022, so it can be tested on history first.
  - **A1, "is there a second BOOST?":** a weekly screen of Solana's busiest pools for any regular, fixed-size buyer
    big enough to matter. It ends in one decision on Jan 4.
- **Blinding:** nothing here read a BOOST coin's price or trades. The one PumpSwap pool scanned is the PUMP token's
  own, and for pump.fun coins' dev locks only supply and cliff amounts were read. Nothing computed #342's rule. No
  price or return of anything was computed. Nothing to log in EXPOSURE_LOG.md.

## The yardstick: what BOOST looks like

| | BOOST (the bot's edge) |
|---|---|
| Timing known ahead? | Yes: first buy ~2 s after graduation, the last at 328-357 s, a buy every ~12 s (VERIFIED, BOOST_MONITOR_OCT26.md) |
| Size known ahead? | Yes: 17.584505 SOL on 62 of 62 coins (VERIFIED, same) |
| Size against the pool | ~21% of the ~85 SOL a coin graduates with (17.58 / 85, the same 20.69% share USDC- and PUMP-quoted coins get; REPORTED/derived). One buy is ~0.61 SOL, ~0.36% of a ~170 SOL two-sided pool. |
| Who else is on it | Snipers and farmers (BEYOND_BOOST.md), but the measured edge survives them |
| Who loses | the protocol's buyback (it pays a higher price), then late buyers at the cliff |

A flow is worth a look only if it scores near this on the first three rows.

## The ranked list

Ranked by what a 1-10 SOL, long-only, Jupiter-first bot could plausibly earn after costs, not by the flow's size.
"Small bot?" is the honest after-cost answer at this size. Test names follow BEYOND_MEMECOINS_OCT26.md's F1 and F2.

| # | Flow | Timing known ahead? | Size against liquidity | Who else is on it | Measured impact | Small bot? | Verdict |
|---|---|---|---|---|---|---|---|
| 1 | **Forced sellers: futures and lending liquidations in SOL** | Levels partly (lending positions are on-chain; CEX positions are not); timing no | Large in a cascade (open interest fell 25-70% in the cascades studied; REPORTED) | Market makers, liquidation hunters, HLP-style vaults | Cascade mechanics studied; no study of the returns after found (REPORTED). Our #342: large coins +2.1% a trade after a 12% drop, but -0.04% on the Solana tokens the wallet can swap | Maybe: SOL on Jupiter costs ~0.5 bp a round trip (VERIFIED, Oct 26) | **LEAD: F3** |
| 2 | **Stablecoin mints on Solana** (the minted dollars get deployed) | No: seen when minted; the deployment after it is the flow | US$100M+ days happen; how much becomes SOL buying is unknown | Everyone watching mint alerts | Mixed: "no systematic effect" (Lyons & Viswanath-Natraj); positive abnormal returns in the 24 h around issuance, after downturns (Ante et al., 565 events) | Daily rule, cheap; low prior | **WEAK LEAD: F4** (historical test first) |
| 3 | **A second BOOST:** any regular programmatic buyer (protocol bots, treasuries, agents) big next to its pool | Would be, by its rhythm | None found (VERIFIED, below) | MEV searchers and copy bots | - | Only if one exists | **SCREEN: A1** |
| 4 | Token unlocks and vesting cliffs | Yes, to the second, on-chain (VERIFIED: 419,788 Jupiter Lock escrows) | 5-35% of a token's supply on one day occurs (VERIFIED) | Funds that can short; "priced in ~30 days ahead" | ~90% of 16,000+ unlocks fall (Keyrock); thin-float tokens -15%, established ~0 (Tokenomist, 236 events) | No: the money is on the short side; thin floats have no borrow market; long-only "after the cliff" has no published support | NO (re-open only with a legal short) |
| 5 | Airdrop claims and the dump after | Yes (claim time announced) | Large at open | Every claimer | 78-94% of wallets sell within 90 days (Delphi); best exits on day 1-3 (CoinGecko) | No repeatable long-only rule; a few events a year | NO |
| 6 | Protocol buybacks: PUMP, RAY, MPLX, JUP, BONK, HYPE | Amount roughly (from fees); timing continuous | PUMP ~US$0.5-1M a day against US$50M DEX volume and US$17.8M reserves; RAY ~US$13-65k a day against US$5.8M; MPLX ~US$3-10k a day against US$1.5M (VERIFIED volumes; buyback sizes REPORTED) | Priced in | "Fail to lift the price" headlines; no study | No: nothing to stand ahead of | NO |
| 7 | Jupiter DCA (Recurring) and limit orders | V1: yes, on-chain; V2 (Jul 2026): no, off-chain until each round | V1 leftovers ~US$3.1k a cycle in all (VERIFIED) | Jupiter's own ±30 s jitter and price checks | - | No, and it would be sandwiching a person | NO |
| 8 | Launchpad buys besides BOOST: pump.fun's tokenized agents, Mayhem's agent, other launchpads | Agents: when US$10 of revenue accrues; Mayhem: random by design | Tiny / random | - | - | No | NO |
| 9 | ETF creations, index and vault rebalances (SOL ETFs, JLP, LST pools) | Flows published the next day | SOL ETFs ~US$1.1B in all by Aug 2026 (REPORTED); creations through prime brokers or in kind (REPORTED, general) | Authorised participants | US-hours timing already tested (F1, seasonality: no clock edge) | No | NO |
| 10 | Corporate SOL treasuries | No: disclosed afterwards (Forward Industries: 6.82M SOL via open market and on-chain buys, Galaxy buying for it) | Large once, then rare | OTC desks | - | No | NO |
| 11 | Epoch-boundary LST steps, stake unlocks | Yes (epoch boundary; lockup dates on-chain) | A step of ~2.6 bps an epoch (JitoSOL's ~4.7% a year / ~182 epochs; derived) | Stake-pool arbitrage | LSTs sit 2-11 bps under value on DEXs (VERIFIED, Oct 26), wider than the step | No: the same as holding JitoSOL, which costs <1 bp to swap | NO (idle money: hold JitoSOL) |
| 12 | Oracle update timing, perp funding clocks | Yes | - | Latency bots | Jupiter's SOL quote within ~1 bp of Binance (VERIFIED, Oct 26); Jupiter Perps updates its oracle inside the trade's transaction (REPORTED) | No: needs perps (no access) and speed | NO |

Already registered elsewhere and not repeated here: the stablecoin dislocation watcher (F2, a mechanical
issuer-arbitrage flow) and the Coinbase premium (F1, slow US flow).

## What I measured (VERIFIED, Nov 6, 23:05-23:40 UTC)

All public and read-only: the public Solana RPC (~115 calls over two passes, at most ~1.4 a second), GeckoTerminal
(~80 calls), DefiLlama (2), OKX (1) and Jupiter's price API (1). Reproduce with research/mechanical_flows_probe.py
(its scan uses a US$100 print floor; the buyback-token scan below used US$50).

1. **Jupiter's legacy DCA program** (`DCA265…`, one getProgramAccounts read, 27,925 order accounts, the 289-byte
   layout decoded). **65 are live** (input left, next cycle not in the past). 14 were created in the last 30 days;
   1,053 were created in Sep 2025 alone. The live orders funded in USDC/USDT add up to **US$3,132 a cycle**. The
   biggest:
   - US$893 a day into MET…;
   - US$621 every 30 min into PYTH (US$545k left, ~6% of PYTH's US$465k of DEX volume a day, but PYTH trades mostly on
     exchanges that arbitrage the DEX price);
   - US$450 a week into JitoSOL.
   
   Everything else is US$100 or less. Six live orders cycle hourly or faster.
2. **Regular buyers in buyback tokens' pools** (GeckoTerminal's last 300 prints of US$50+ in each token's two largest
   pools):
   - **PUMP:** the PumpSwap pool (US$22.2M reserve, 1.1 h of prints) and Orca (US$2.6M, 0.3 h): no regular buyer.
   - **RAY:** no regular buyer.
   - **MPLX and JTO:** wallets buying the same size each time, US$53-155 a buy (one: US$155 on 10 buys, a
     coefficient of variation of 0.00) every ~15-110 min with irregular gaps. That looks like DCA rounds (not
     checked). Each buy is **0.002-0.07% of the pool's reserve**, a fifth or less of a BOOST buy's share.
   - **The busiest non-pump.fun pools** (ZEC, cbBTC, BIRB, wETH, PYUSD, PUMP/SOL Orca, USDG, CARDS; prints of
     US$100+): no regular, fixed-size buyer.
   - The window is short (0.3-24 h a pool), so slow agents can be missed. That is why A1 repeats the scan weekly.
3. **PUMP's buyback against its market:** pump.fun's launchpad alone earned US$0.93-1.23M a day from Oct 27 to Nov 5
   (DefiLlama fees API). Half of all net revenue buys PUMP (REPORTED), so roughly US$0.5-1M a day. PUMP's DEX volume
   was US$50.3M over 24 h with US$17.8M of reserves (GeckoTerminal, 23:12 UTC). That is 1-2% of a day's DEX volume,
   or ~0.2% of the reserves an hour, before any exchange volume. The same snapshot for the other buyback tokens:

   | Token | Price | DEX volume 24 h | DEX reserves |
   |---|---|---|---|
   | RAY | 1.80 | US$5.8M | US$8.9M |
   | JUP | 0.24 | US$3.1M | US$4.3M |
   | MPLX | 0.076 | US$1.5M | US$1.2M |
   | ORCA | 1.37 | US$0.51M | US$1.75M |
   | BONK | - | US$0.50M | US$1.64M |
   | PYTH | 0.066 | US$0.47M | US$0.73M |
   | JTO | 0.34 | US$0.19M | US$1.08M |
4. **Jupiter Lock vesting** (`LocpQ…`, 419,788 escrows of 296 bytes; one sliced read of the schedule fields, then
   the mints and supplies). 19,032 live escrows have a cliff amount.
   - **Due in the next 60 days:** 588 escrows on 226 tokens; 104 token-days of 1%+ of supply, 48 of 5%+.
   - **The last 180 days:** 3,806 escrows on 693 tokens; 480 token-days of 1%+, 225 of 5%+.
   - **Liquidity today:**
     - Due: 2 tokens with US$100k+ of DEX reserves (BERRIE 10% on Nov 30, OTC 34% on Nov 24), both with US$0-10 of
       volume a day.
     - Past: 5 tokens with US$100k+, one with US$1M+ (YZY, 10% on Aug 16, US$470 of volume a day).
   - Liquidity is today's, not at the cliff, so tokens that collapsed after their cliff look worse than they were. But
     the large tokens' unlocks (JUP, PYTH, W, JTO) are not on this program at all. 44 of the due tokens and 85 of the
     past ones end in "pump" (dev locks on pump.fun coins); only their supply and cliff amounts were read.
5. **Data for the tests:**
   - OKX's public liquidation endpoint returned the last 100 SOL-USDT-SWAP liquidations, covering 14:55-22:02 UTC
     (~7 h). A poll every minute captures all of them; history is not kept.
   - DefiLlama's stablecoin API has USDC circulating on Solana daily from 2022-05-12 (1,640 points; US$7.05B on Nov 6).
   - No return was computed from either.

## The flows, a paragraph each

**Forced sellers (1).** A liquidation is a sale nobody chose, at a price nobody negotiated. In a cascade the
exchanges' engines dump positions into the book until open interest has fallen 25-70% (Garcia Seuma, seven BTC
cascades, REPORTED). After Oct 10, 2025, Hyperliquid's book liquidity stayed impaired for longer than spreads showed
(Lim, REPORTED). If any of that selling overshoots, the buyer of last resort is paid, and a SOL buy on Jupiter costs
~0.5 bp. What's unknown is whether the bounce survives the hour. The repo's closest result is #342: large coins
bounced after 12% drops (+2.1% a trade held out), but on the Solana tokens the bot's wallet can swap it showed nothing
(-0.04% over 1,270). F3 asks a narrower question, conditioning on *forced* selling minute by minute. Solana's
lending protocols (Kamino, MarginFi, Jupiter Lend, Save) keep every position on-chain, so their liquidation prices
could be mapped ahead. No public map exists (REPORTED), and their liquidators sell through Jupiter within the same
seconds, so F3 starts with exchange liquidation feeds.

**Stablecoin mints (2).** Circle and Tether mint to large customers who then do something with the dollars. If part
of a big Solana mint becomes SOL buying over the next day or two, the mint is a public warning of a buyer. The
evidence is mixed and mostly on Bitcoin. Griffin & Shams (2020) tied Tether issuance to price rises in 2017-18.
Lyons & Viswanath-Natraj found issuance follows peg pressure and found no systematic price effect. Ante, Fiedler &
Strehle (565 events) found downturns in the week before issuance and positive abnormal returns in the 24 h around it,
much of that at the same time as the mint. Cheap to settle: daily data back to 2022 (F4).

**A second BOOST (3).** The general version of what the bot already does: a wallet that buys the same token in
similar sizes on a clock. Jupiter's own help pages say DCA rounds get ±30 s of random padding because a clock is
front-runnable. The scans above found clock-like buyers, but all small (US$53-155, 0.002-0.07% of the pool). A1 makes
this a weekly screen with a stop date, so the question gets answered instead of re-asked.

**Unlocks (4).** The best-documented effect on this list. It sits on the side the owner can't take: borrow-and-sell
needs a lending market in the token (thin floats have none) or perps (no access). The schedules are free on-chain only
for small projects that use Jupiter Lock or Streamflow. The large tokens' calendars come from Tokenomist or
DefiLlama's emissions API, both paid (DefiLlama answered HTTP 402, BEYOND_MEMECOINS_OCT26.md). Kept as a "don't
hold into a cliff" note for any future token strategy.

**Airdrops (5).** JUP's first claim (Jan 31, 2024) opened near US$0.42 and traded above US$0.72 within hours
(REPORTED). Most claimers sell within 90 days (Delphi: 78-94% of 3.7M wallets). A handful of large Solana claims a
year can't be tested to a decision.

**Protocol buybacks (6).** By size: HYPE (US$645M in 2025 to mid-October), PUMP (US$138M from July), RAY (US$100M),
JUP (US$58M), BONK (US$27M), MPLX (US$14M), JTO (US$1M), ORCA (US$0.7M); CoinGecko, REPORTED. PUMP's runs "in small
chunks, all day" from 50% of net revenue for a year from Apr 28, 2026 (REPORTED). RAY's uses 12% of swap fees, sized
from the prior day (REPORTED). MPLX spends half of the previous month's revenue "throughout" the next month (REPORTED).
Jupiter's co-founder proposed ending JUP's in Jan 2026 after US$70M bought little price (REPORTED; outcome not found).
Hyperliquid's runs continuously and Hyperliquid restricts Ontario (REPORTED). A flow that is 1-2% of a day's volume,
smooth and public is priced in. Nothing to stand ahead of.

**Jupiter DCA and limit orders (7).** V1 kept every order in an on-chain account; V2 (Trigger DCA, from July 2026)
keeps orders off-chain in a custodial vault and reveals each round only as it runs (Jupiter docs, REPORTED). The old
program is nearly empty (measured above). Ethics aside, the leftovers are too small.

**Launchpad buys besides BOOST (8).** pump.fun's tokenized agents (Mar 2026) route agent revenue to buy back their
token once US$10 accrues (REPORTED): tiny and unscheduled. Mayhem mode's agent trades an extra 1B tokens for 24 h with
a random action set, then burns what's left (REPORTED): random by design. No other launchpad buys its own launched
coins after migration (BEYOND_BOOST.md, Oct 5; no 2026 source says otherwise).

**ETFs, treasuries, rebalances, epochs, oracles (9-12).**
- **SOL ETFs:** ~US$1.1B of inflows by Aug 2026 (REPORTED), flows published the day after. US-hours timing is already
  covered by F1 and the seasonality NO.
- **Treasuries:** buy through prime brokers and disclose afterwards (REPORTED).
- **JLP and LST pools:** don't trade to rebalance.
- **An LST's epoch step:** is exactly its staking yield, which holding JitoSOL already earns.
- **Oracle-timing and funding-clock trades:** need perps and speed.

## The three tests (sketches to register; the owner decides)

Each is written to be frozen in code before its window opens. Same conventions as F1 and F2: one decision per test,
95% intervals resampling whole calendar weeks, the reader keeps only trades closed by the read time.

### F3. Forced sellers in SOL (paper; needs a minute recorder on the home PC)

| | |
|---|---|
| Rule (to freeze) | L(m) = USD value of SOL **long** liquidations (side sell) in UTC minute m. The sources are OKX SOL-USDT-SWAP (public REST, polled each minute, de-duplicated on time, side, price and size; contracts x the instrument's contract value) plus Binance's `!forceOrder@arr` stream for SOLUSDT. Binance pushes at most one order per symbol per second, a lower bound (REPORTED, Binance docs). **Event** when L(m) >= max(US$250k, the 99.9th percentile of the previous 14 days' minutes, 10+ days present). **Buy** SOL with 500 USDC at the first Jupiter quote at least 60 s after minute m ends; **sell** at the first quote at least 60 min after the buy. One position at a time; events while in are skipped. Net = USDC back / USDC in - 1, minus two 0.0001 SOL network fees. |
| Excess | net minus SOL's mean 60-minute return over all minutes of the same calendar week (from the same quotes) |
| Data | a new `--liq` mode for research/beyond_recorder.py: the OKX poll (1,440 calls a day), the Binance stream, Jupiter quotes both ways each minute (2,880 a day). First check that OKX and Binance answer from the home connection. |
| Window | entries from the recorder's 15th day (14 days build the percentile) to 2027-04-30 |
| Read once | at the later of 2027-03-01 and 60 trades, or 2027-05-01 regardless; before then only the trade count |
| Verdict | EDGE if 60+ trades and both the mean net and the mean excess have intervals above 0; NO EDGE otherwise. Beside it, deciding nothing: exits at 15 min and 4 h, and a drop-matched control (minutes with as large a 15-minute fall but L below its median), to tell forced selling from any fall. |
| Power, honestly | A 60-minute SOL return after a liquidation burst probably has an sd of ~1-1.5% (assumed). At 60 trades the half-width is ~0.25-0.4%, so only a large effect (+30-40 bps a trade or more) shows; at +30 bps and ~100 trades a year, that is ~US$25 a month on US$1,000. |
| Blinding | It reads SOL prices after Oct 23 but never computes #342's rule (12% falls, large coins, exchange prices), and its reports must not either. It reads nothing of BOOST. |

### F4. Stablecoin mints on Solana (historical TRAIN/TEST now, then a forward window)

| | |
|---|---|
| Rule (to freeze) | S(d) = USDC + USDT circulating on Solana at DefiLlama's daily point d (stablecoins.llama.fi, ids 2 and 1); D(d) = S(d) - S(d-1). **Signal** on day d when D(d) > 0 and D(d) >= the q-th percentile of the previous 180 values of D (150+ present). **Buy** SOL at the open of day d+2, hold h days, one position at a time. Prices are Binance SOLUSDT 1-hour candles (data.binance.vision; Jupiter's SOL quote tracks Binance within ~1 bp). Cost 1 bp a round trip. |
| Point in time | the two-day lag allows for DefiLlama's daily point being final some hours after its time stamp. Check this on recent days before freezing (when does day d's value stop changing?). If it is final by d+1 00:00 UTC, the lag becomes one day, decided before any return is read. |
| TRAIN | 2022-06-01 to 2024-12-31: 9 versions (q 80/90/95 x h 1/3/7 days); pick by the excess interval's lower bound |
| TEST | 2025-01-01 to 2026-09-30, the pick read once. It ends before October so it can't overlap #342's forward window. |
| Excess | gross minus SOL's mean h-day return over every day of the same calendar month, minus costs |
| Verdict | EDGE if TEST's mean excess interval is above 0; then a forward window from 2026-11-09, read once at 2027-11-08 the same way. NO EDGE closes it. |
| Power, honestly | ~25-40 signals a year at q 90 and h 3, so TEST has ~50-60 trades. A 3-day SOL return has an sd of ~7%, so the half-width is ~2%: only a big effect shows. The prior is low (above). Cost: an afternoon, free data. |

### A1. Is there a second BOOST? (a mechanism screen; one decision)

| | |
|---|---|
| What runs | Each Monday 00:00-01:00 UTC from 2026-11-09 to 2027-01-04 (9 scans), three runs of research/mechanical_flows_probe.py: `scan --top 40`, then `scan` on PUMP, RAY, MPLX, JTO, ORCA, JUP and BONK, then `dca`. The `--top` list leaves out pump.fun's venues (BOOST blinding); the PUMP token's own pools are fine. |
| A candidate | One wallet in one pool with **10+ buys** whose gaps' coefficient of variation is < 0.5 and sizes' < 0.25. Its median buy is **>= 0.25% of the pool's reserve** (a BOOST buy is ~0.36%), its buys in the window add to **>= 2% of the reserve**, and it is seen in 2+ weekly scans. Not a candidate: a wallet filling one person's orders (DCA vaults or their keeper), since front-running a person is a sandwich. |
| Decision, read once on 2027-01-04 | **FOUND:** register a front-run test for that agent before reading any of its prices: buy k s before its predicted print, sell after it, at Jupiter quotes, net of costs. **NONE:** close the topic until a new launchpad or protocol mechanism appears. |
| Cost and limits | ~65 GeckoTerminal calls a week and one ~17 MB RPC read. GeckoTerminal keeps only a pool's last 300 prints (0.3-24 h here), so a slow agent in a busy pool can be missed. A Helius websocket version would see everything but costs credits; build it only on FOUND. |

## VERIFIED here vs REPORTED

VERIFIED (read or computed today from public endpoints; research/mechanical_flows_probe.py reproduces the chain reads
and the scans; raw files stayed in the scratch folder): the legacy DCA program's counts and live orders; the
repeat-buyer scans; the DEX volumes and reserves (GeckoTerminal snapshot); pump.fun's launchpad revenue (DefiLlama);
Jupiter Lock's escrow counts, cliffs, shares of supply and today's liquidity; OKX's liquidation endpoint depth;
DefiLlama's Solana USDC history. From earlier rounds: BOOST's numbers (BOOST_MONITOR_OCT26.md), Jupiter's SOL cost and
its tracking of Binance, and the LST discounts (BEYOND_MEMECOINS_OCT26.md).

REPORTED (from others, not re-derived): every buyback size and policy; Jupiter V2's privacy and DCA jitter; the
unlock, airdrop, stablecoin and liquidation studies; ETF and treasury figures; Hyperliquid's Ontario restriction;
Binance's liquidation-stream sampling; Jupiter Perps' oracle design; Mayhem and tokenized-agent mechanics. "Derived"
marks arithmetic on reported numbers (BOOST's 21% share, the ~2.6 bp epoch step).

Sources:
- Jupiter: [Trigger DCA docs](https://developers.jup.ag/docs/trigger/dca),
  [Trigger overview (orders off-chain until triggered)](https://developers.jup.ag/docs/trigger),
  [July 2026 changelog (Recurring deprecated)](https://developers.jup.ag/changelog/2026-07),
  [Recurring orders, ±30 s variance](https://docs.jup.ag/user-docs/trade/spot/recurring-orders),
  [Perps price oracles](https://docs.jup.ag/user-docs/trade/perps/technical-reference),
  [JUP buyback pause proposal](https://stocktwits.com/news-articles/markets/cryptocurrency/jupiter-ticks-higher-as-ceo-weighs-pausing-buybacks-after-70-m-spent-in-2025/cmxo41nR4Gj),
  [why JUP buybacks may end](https://altfins.com/crypto-news/crypto-news-summary/165554).
- pump.fun: [The Block, 50% buyback program](https://www.theblock.co/post/399288/pump-fun-burns-370-million-pump),
  [CoinDesk](https://www.coindesk.com/markets/2026/04/29/pump-fun-burns-36-of-pump-supply-in-usd370-million-wipe-locks-50-revenue-into-ongoing-buybacks),
  [buyback mechanics guide (low-grade source)](https://megateway.pages.dev/academy/pump-token-buyback-burn-explained/),
  [tokenized agents](https://www.kucoin.com/news/flash/pump-fun-launches-tokenized-agents-for-automated-token-buybacks),
  [The Defiant](https://thedefiant.io/news/defi/pumpfun-launches-automated-buyback-tool-for-ai-agent-tokens),
  [Mayhem mode](https://en.cryptonomist.ch/2025/11/12/pump-fun-mayhem-ai-trading).
- Buybacks: [CoinGecko 2025 buyback table](https://www.coingecko.com/research/publications/token-buybacks),
  [Raydium pace 2026](https://solanacompass.com/news/raydiums-ray-buyback-pace-hits-its-highest-level-since-early-2026-with-150k-acquired-in-three-days),
  [Metaplex dashboard](https://cryptobriefing.com/metaplex-public-dashboard-mplx-token/),
  [Metaplex March 2026 round-up](https://metaplex-website.vercel.app/blog/articles/metaplex-march-round-up-2026),
  [Hyperliquid's share of buybacks](https://crypto.news/hyperliquid-commands-nearly-half-of-crypto-buybacks-says-citrini/),
  [Hyperliquid restricted countries](https://www.datawallet.com/crypto/hyperliquid-supported-and-restricted-countries).
- Unlocks and airdrops: [Keyrock, 16,000+ unlocks](https://keyrock.com/from-locked-to-liquidity-what-16000-token-unlocks-teach-us/),
  [Tokenomist](https://tokenomist.ai/research/do-token-unlocks-crash-prices),
  [Delphi via BeInCrypto](https://beincrypto.com/delphi-airdrops-over-wallet-dump-rate/),
  [CoinGecko, when to sell airdrops](https://www.coingecko.com/learn/when-to-sell-airdrops),
  [JUP claim day](https://unchainedcrypto.com/jupiter-traders-claim-whopping-545-million-jup-tokens-in-first-8-hours-of-airdrop/).
- Stablecoins: [Lyons & Viswanath-Natraj (VoxEU)](https://cepr.org/voxeu/columns/stable-coins-dont-inflate-crypto-markets),
  [Ante, Fiedler & Strehle (BRL WP 11)](https://www.blockchainresearchlab.org/wp-content/uploads/2020/05/The_Influence_of_Stablecoin_Issuances_on_Cryptocurrency_Markets_BRL_Working_Paper_No_11.pdf),
  [published version](https://ideas.repec.org/a/eee/finlet/v41y2021ics1544612320316810.html).
- Liquidations: [Garcia Seuma, cascade engine](https://arxiv.org/pdf/2608.03616),
  [Garcia Seuma, early warnings](https://arxiv.org/pdf/2607.27070),
  [Lim, Hyperliquid after Oct 10, 2025](https://journals.lincoln.ac.nz/index.php/JFDA/article/view/1395),
  [Binance liquidation stream](https://developers.binance.com/docs/derivatives/usds-margined-futures/websocket-market-streams/All-Market-Liquidation-Order-Streams),
  [Solana lending liquidation data (Allium)](https://docs.allium.so/historical-data/supported-blockchains/solana/solana/lending/liquidations).
- ETFs and treasuries: [SOL ETF flows](https://solanacompass.com/news/us-spot-solana-etfs-cross-119-billion-in-cumulative-inflows-as-bsol-claims-80-market-share),
  [Forward Industries](https://www.theblock.co/post/370640/forward-industries-kicks-off-1-6-billion-solana-treasury-with-6-8-million-sol-acquisition),
  [Arkham on Galaxy's buying](https://info.arkm.com/research/forward-industries-solana-treasury-company-multicoin-jump-galaxy).

Files: this page; research/mechanical_flows_probe.py (read-only probes: `dca`, `locks`, `scan`). Nothing in memebot/
changed.
