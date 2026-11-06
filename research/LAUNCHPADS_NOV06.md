# Other launchpads, and what pump.fun changed since mid-October (Nov 6)

## In plain English

- **No other launchpad has anything like BOOST.** BOOST is a fixed amount (17.58 SOL), spent by one pump.fun wallet
  on every new graduate, in ~29 buys at a fixed rhythm, ending at a known time. Nothing else does that. I read the
  programs themselves (Raydium LaunchLab's interface file, Meteora's bonding-curve source code, published Nov 5) and
  the docs of the rest: none has a buyback of the coin it just graduated. On-chain, the new pools of LaunchLab and
  Meteora graduates are traded by many unrelated wallets in their first minutes, never by one platform wallet on
  every pool.
- **The buybacks that do exist are the wrong kind for us.** Most launchpads spend their fees buying their OWN token
  (BONK, RAY, JUP, MET, STONK, CLANKER, SUN, LIGHT, PONS). A few buy coins, but not at a moment a bot can stand in
  front of: StonkFun buys its ten biggest coins "every few minutes", Pons lets a creator turn on a small fee-funded
  buyback that runs whenever fees are swept (the tokens then vest for five years), and four.meme's X Mode is said to
  burn the launch's anti-bot fees after graduation (one-off, size unknown, unverified). Others do the opposite and
  SELL into the pool by program: Flap.sh's tax coins sell their tax, Zora's hook sells its fees on every trade.
- **The others are small and shrinking.** In early November pump.fun's curves traded ~$120M a day. Meteora's curves
  (Bags, Jupiter Studio, Moonshot and others) ~$8M, Raydium LaunchLab (bonk.fun, StonkFun and ~5,000 named
  "platforms") ~$8M, Flap.sh on BNB Chain ~$7M, Pons on Robinhood Chain ~$4M (from $77M a day in September), four.meme
  ~$0.5M; Believe, Heaven, Boop, SunPump, Zora and Virtuals are near zero. LaunchLab graduates at most ~33 coins a day
  across all its platforms; Meteora's curves ~250-500, but most raise only ~11 SOL before graduating (pump.fun's
  raise 85 SOL); BOOST alone buys back ~650-700 pump.fun coins a day.
- **Verdict: nothing to test.** Our approach (buy late on the curve, sell into a known buyer) needs a known buyer.
  Only pump.fun has one. The rest would need a new chain or a new program integration for no bid to sell into.
- **pump.fun: nothing announced about BOOST, and its switch, size and wallet are unchanged (checked on-chain tonight).
  But the buyback got faster on Nov 4.** Since Nov 4 the agent buys every ~11.3 s instead of ~11.9 s (53 Solana
  slots instead of ~55.5; the chain's slot time didn't change, so this is pump.fun retiming its agent), so the
  buyback now ends ~327 s after graduation (317-338 s) instead of ~338 s (331-356 s). The bot sells at 294-306 s, so
  it still sells inside the buyback, but with ~11-32 s to spare instead of ~25-50 s. One more step like this one
  would put the end at the sale window's edge, and the buyback monitor as built wouldn't necessarily flag it. This is
  the one finding that touches the edge directly (section 1c). No code was changed.

## The table

V = VERIFIED here (program code or interface file, on-chain read with the public RPC, or the platform's own docs for
docs-level facts); R = REPORTED (third parties, DefiLlama's methodology notes, news). Volumes: DefiLlama, curve trading
only, mean a day Nov 1-5 (V for the numbers DefiLlama publishes; what they count is R).

| Launchpad | Chain | Mechanism after graduation | Predictable flow? | Size | Carries over? |
|---|---|---|---|---|---|
| **pump.fun (BOOST)** | Solana | PumpSwap pool; the boost agent buys 20.69% of the raise back in ~29 buys | **Yes: a buy every ~11.3 s from ~1 s to ~327 s** (V; ~11.9 s to ~338 s before Nov 4) | 17.5845 SOL a coin, ~650-700 coins a day (V) | What we trade |
| Raydium LaunchLab (bonk.fun, StonkFun, Sapling, ~5,000 platforms) | Solana | CPMM pool, LP burned/locked per platform; fees buy RAY (25% of Raydium's 0.25%) and, on bonk.fun, BONK | No buyer of the coin (V: no such instruction; many unrelated payers on new pools) | ~33 graduations a day in all (V); $7.6M/day | No |
| StonkFun (a LaunchLab platform) | Solana | ~60% of revenue buys STONK; "ecosystem burns" buy the top-10 coins by market cap every few minutes | Continuous, top coins only, not new graduates (R) | undisclosed; volume $2.3M/day, from $32M in Sep | No |
| Meteora DBC (Bags, Jupiter Studio, Moonshot, Believe, ...) | Solana | DAMM v2 pool opened at the curve's end price, LP locked (>= 10%); fees to partner/creator, Meteora buys MET, Jupiter JUP | No buyer of the coin (V: program source; signers on new pools) | ~250-500 small graduations a day (raise ~11 SOL), $7.8M/day (V) | No |
| Heaven | Solana | Own AMM, no curve or graduation; 100% of fees buy LIGHT | No (R) | ~$0 (inactive) | No |
| Boop | Solana | Raydium pool at ~400 SOL market cap; 5% of supply airdropped to BOOP stakers at graduation | A SELL flow (R) | ~$0 (inactive) | No |
| Believe / Launchcoin | Solana | Meteora DBC; fees to creator/protocol | No (R) | $61 of fees in 30 days | No |
| Moonshot | Solana | Meteora DBC (R) | No (R) | $414/day of fees | No |
| Jupiter Studio | Solana | DBC -> DAMM v2, LP locked, 1-2% fee 50/50 creator/Jupiter forever; anti-sniper fee decays in minutes | No (V: Jupiter docs) | $31/day of fees | No |
| Bags | Solana (+ Robinhood Chain) | DBC -> DAMM v2; 1% creator royalty forever | No (R) | $15k/day of fees | No |
| Flap.sh | BNB Chain (+ others) | PancakeSwap; tax coins collect tax in the token and SELL it into the main pool past a moving threshold; dividend/burn buckets | A SELL flow, triggered by the next main-pool trade (V: Flap docs) | $6.7M/day | No (chain; a sell flow) |
| four.meme | BNB Chain | PancakeSwap, LP burned; X Mode: anti-sniper fees above 1% buy back and burn the coin after graduation | One-off buyback after graduation (R, unverified) | unknown; $0.5M/day | No (chain; tiny, unverified) |
| Pons V2 | Robinhood Chain | Uniswap v4 with Pons's hook, LP locked forever; optional creator buyback slice of fees, run at fee sweeps, tokens vest 5 years | Small, at sweeps, opt-in (V: Pons docs) | $4.1M/day, from $77M in Sep | No (chain; size and timing loose) |
| Zora | Base | Uniswap v4 hook collects fees on every swap and SELLS them into the backing coin | A SELL flow inside every swap (V: Zora docs) | $3.4k/day | No |
| Clanker | Base (+ others) | Uniswap v4; fees 80% -> 5% over 30 s, sniper auctions; protocol fees buy CLANKER | No buyer of the coin (V: docs; R: CLANKER buyback) | $38k/day of fees | No |
| Virtuals | Base (+ others) | Curve to 42k VIRTUAL, then Uniswap; 1% agent tax to creator/treasury | No (R) | $1.8k/day | No |
| SunPump | Tron | SunSwap, LP burned; revenue buys SUN monthly | No (R) | $16/day of fees | No |

How "no buyer" was checked on-chain (V, research/launchpad_probe.py): pump.fun's BOOST is one wallet signing ~29
buys into every new pool. On the new pools of LaunchLab and Meteora graduates, the fee payers of a sample of the
first 400 s of transactions were mostly different wallets (22-29 of 30 on each busy pool), and nothing but the
migrators, a high-frequency router and a dust sniper showed up on two pools (sections 2a and 2c: 3 LaunchLab and 6
Meteora graduations read).

## 1. pump.fun since mid-October

### 1a. What was announced or reported (R unless marked)

- **Oct 16-17:** a 0.45% app fee (0.40% with a referral) on trades made in pump.fun's website and mobile app, and a
  referral program ([TokenPost](https://www.tokenpost.com/news/business/33804),
  [Crypto Briefing](https://cryptobriefing.com/pumpfun-zero-fee-solana-app-referral/)). It applies to trades sent
  through pump.fun's app; the bot trades through Jupiter's /build, and DefiLlama counts the fee only on "pump.fun
  website trades". No effect on the bot's costs (R; nothing in the programs changed, below).
- **Oct 19, 17:47 UTC:** the curve and PumpSwap programs were redeployed (V, research/PUMPFUN_WATCH_OCT26.md;
  research/LIVE_PATH_OCT26.md found only an appended event field).
- **Oct 22:** pump-sdk 4.3.0 / 4.3.1. V: the IDLs of pump, pump_amm and pump_fees are byte-for-byte the same as
  4.2.0's (Oct 19); only the SDK's creator-fee collection and its bundled swap code changed. pump-swap-sdk's last
  release is still 2.2.0 (Oct 19).
- **Nov 1-2:** the 4x referral bonus ended; referrers get 37.5% of the app fee, the rest goes to "Callout Rewards"
  ([PrimeXBT](https://primexbt.com/news/pump-fun-cuts-referral-share-to-37-5-as-4x-boost-ends/),
  [RootData](https://www.rootdata.com/news/811602)).
- **Nov 3-6:** ~$5.0M of PUMP bought back in a week; NEAR tokens in the app (Nov 4); 76,111 SOL moved from fee
  accounts to Kraken (Nov 6, [crypto.news](https://crypto.news/pump-fun-sol-kraken-transfers-robinhood-criticism/)).
  The same article lists traders' proposals (higher starting market caps, "compounding liquidity", fewer callout
  rewards): proposals by users, not pump.fun.
- **BOOST:** nothing announced since the Oct 14 "$106M injected" figure. No post in pump.fun's developer channel since
  #47 (Oct 13) (V: t.me/s/pump_tech_updates), no commit to pump-public-docs since Oct 13 (V: 639b87f). Searches for a
  change, an end date or an anti-farming rule found none.

### 1b. On-chain today (V, Nov 6 ~23:05 UTC)

- **Programs:** curve and PumpSwap last deployed at slots 458921440 / 458921517 (Oct 19 17:47 UTC), fees at 456132171
  (Oct 12), Mayhem at 452655053 (Oct 2). No redeploy since Oct 19. Upgrade authority for all four: `7gZufww...`.
- **PumpSwap GlobalConfig:** `boost_enabled` 1, `buyback_basis_points` 5000, boost authority `HTVZVEQ...iy2S5r`; base
  fees 20 / 5 / 5 bps (LP / protocol / creator, the non-SOL rates). Unchanged.
- **The buyback on 24 graduations, Nov 5 17:37 - Nov 6 22:50** (research/boost_monitor_calibrate.py --n 24): 14
  boosted, 9 Mayhem (unfunded, 39% of the 23 SOL coins; 44% on Oct 25-26), 1 not a coin. On all 14: **17.584505 SOL**
  spent, signed by HTVZ, vault emptied; **29 buys** (27-30); first buy a median 1 s after the migration (0-15 s).
  All as on Oct 25-26. **But: median gap 11 s on all 14 (12 s on all 62 of Oct 25-26), last buy 317-338 s, median
  328.5 s (328-357 s, median 340.5 s on Oct 25-26).**
- **The agent's pace:** 966 successful HTVZ transactions in the last 1.14 h, ~850 buys an hour, so ~700 boosted
  graduations a day at tonight's pace (all quotes).
- **In passing:** version-1 Solana transactions are now in use (a `getTransaction` asking for at most version 0 was
  refused on a LaunchLab pool's transaction). The bot's own reads already ask for version 1
  (memebot/data/solana_rpc.py, analysis/entities.py, analysis/reputation.py).

### 1c. The rhythm change (research/boost_rhythm_study.py)

One boosted graduation every 12 h from Oct 26 to Nov 6 (V; the run was cut off by a container restart before it
reached Oct 18-25, which research/BOOST_MONITOR_OCT26.md covers for Oct 25-26). Per coin: the agent's buys, the mean
gap between them in seconds and in Solana slots, the chain's milliseconds per slot over the same minutes, the first
and last buy after the migration.

| | coins | gap between buys | in slots | ms a slot | buys | first buy | last buy |
|---|---|---|---|---|---|---|---|
| Oct 26 09:05 - Nov 3 21:37 | 18 | 11.86 s (11.71-13.00) | 55.5 (54.4-61.0) | 213.8 (211.5-215.4) | 29 (27-30) | 2 s (0-7) | **338.5 s** (331-356) |
| Nov 4 21:40 - Nov 6 10:48 | 4 | 11.30 s (11.24-11.32) | 52.9 (52.7-53.0) | 213.8 (213.4-214.0) | 30 (29-30) | 0.5 s (0-1) | **327 s** (318-328) |
| Nov 5 17:37 - Nov 6 22:50 (calibration, 1b) | 14 | 11 s (whole seconds) | | | 29 (27-30) | 1 s (0-15) | **328.5 s** (317-338) |
| Oct 25-26 (BOOST_MONITOR_OCT26.md) | 62 | 12 s (whole seconds) | | | 29 (26-31) | 2 s (1-7) | **340.5 s** (328-357) |

Medians, ranges in brackets; the gaps over 12.2 s are coins where the agent missed a turn or two. Three Nov 6 coins
read buy by buy had slot gaps of 48-59 (mean ~53) and second gaps of 11-13 s.

- **What changed:** the agent now waits ~53 slots between buys instead of ~55.5, while Solana's slot time stayed at
  ~214 ms. So it is pump.fun's agent, not the chain: its buys come ~0.55 s sooner each time, and over 28 gaps the
  buyback ends ~12-15 s earlier. Amount (17.584505 SOL), number of buys (~29), signer (HTVZ) and the switch are the
  same. **It changed on Nov 4 between 12:56 and 19:02 UTC:** a second pass sampled every 3 h over Nov 3 21:49 - Nov 4
  21:59 found 56.0 slots (Nov 3 21:49), 54.5 (03:50), 58.8 (06:49, ragged: 28 buys), 55.7 (12:56), a ragged buyback
  at 15:59 (23 buys in its rhythm, 59.7 slots, first buy 12 s late), then 53.1 (19:02) and 52.8 (21:59); the first
  pass's 09:38 coin was ragged too (27 buys, 61.9 slots). That looks like the agent being restarted and retimed
  during the day. No program was redeployed, no config field
  changed and nothing was announced: the agent runs off-chain and pump.fun can retime it at will.
- **What it does to the bot:** the sale fires on the agent's buy from 294 s, by 306 s at the latest (#263). With
  buys every ~11.3 s there is still always one inside 294-306 s, and the last buy now comes at 317-338 s: the sale
  still lands inside the buyback, with ~11-32 s to spare (median ~22 s) instead of ~25-50 s. The price path the edge
  was measured on (F, Oct 2-16) had the slower rhythm; whether the faster one changes the price at 300 s is an
  outcome question this study can't and doesn't ask.
- **The monitor won't flag it as it stands.** Its last-buy alert needs 12 of the last 20 coins below ~320 s (the 7-day
  baseline's band); on Nov 5-6 it was 3 of 14 (317, 317, 318). Its gap band is 9-15 s. And its baseline is the
  median of the previous 7 days, so a step that stays inside the band becomes the new normal within a week, and the
  next step is judged from there.
- **How close the edge is:** the last buy comes at ~28.7 gaps (338.5 s / 11.86 s before, 327 s / 11.30 s after). One
  more step like Nov 4's (to ~10.75 s) puts the median end at ~308 s, right at the sale window's 306 s edge, so about
  half the sales would come after the buyback; two steps (~10.2 s, end ~293 s) put the end before the window opens.
  A step of that size moves the last buy ~15 s, inside the monitor's ±20 s band, so the monitor could miss it unless
  it has a fixed floor (final section).
- **For the registered tests:** Nov 4 falls inside the windows of the night test, P, the entry-level test, the
  give-ups test and the certification. Nothing was seen of their outcomes here; the point is only that the buyback
  they measure changed shape mid-window (a mechanism fact worth a line in research/STATUS.md, not an amendment).

## 2. Solana launchpads in detail

### 2a. Raydium LaunchLab, bonk.fun and the other LaunchLab platforms

- **Program (V):** `LanMV9...` (last deployed Sep 11). Its interface (raydium-io/raydium-idl, raydium_launchpad
  v0.2.0) has 25 instructions: buy/sell (exact in/out), initialize (SPL, Token-2022), vesting, fee claims (protocol,
  platform, creator, migration), config admin, and two migrations (`migrate_to_amm`, `migrate_to_cpswap`). **None
  buys the coin after graduation.** Migration moves the curve's remaining tokens and the raised quote into a Raydium
  CPMM pool and burns or locks the LP per the platform's split (`burn_scale` / `platform_scale` / `creator_scale`).
- **Global configs (V, all 652, one per quote mint):** protocol fee 0.25% (2500 per million) everywhere, migration fee
  0, and the same migration wallet `RAYpQbFN...` for all. SOL config: a raise of at least 24 SOL (each launch sets its
  own; a SOL graduate read here raised exactly 85 SOL, the default).
- **Platforms (V):** 5,179 platform configs. Anyone can make one and name it: 29 are called "letsbonk.fun", 134
  "StonkFun". The one listed as LetsBonk's in Chainstack's letsbonk-fun-bot reference (`FfYek5...`, R) has a 1.25%
  platform fee and burns 99.9999% of the LP (V); StonkFun's configs take 1% plus 0.5% to the creator and keep 100%
  of the LP. Fees: DefiLlama's notes say 25% of Raydium's fee buys RAY, and bonk.fun puts ~50% of its fees into BONK
  buy-and-burn (R). The LaunchLab AMM v4 path (wallet `RAYzrepo...`) signed 50 transactions Oct 9 - Nov 6 (V).
- **Graduations (V):** the migration wallet signed 504 successful transactions in 370 h: **at most ~33 graduations a
  day across every LaunchLab platform** (some of its transactions aren't migrations).
- **After graduation (V, the probe's `signers launchlab`, 6 of the wallet's transactions over Oct 26 - Nov 6):** one
  wasn't a migration, two pools were too busy since to page back to their first minutes (the probe reads at most
  6,000 signatures a pool); of the three read, an 85-SOL SOL graduate (platform "GENESIS")
  had 1,345 transactions on its new pool in the first 400 s, 30 sampled from 23 different fee payers (none more
  than 3); a 75.4-hSOL graduate (platform "Sapling") 268, 30 sampled from 22 payers (the top one, 7, is a
  high-frequency Jupiter/DFlow router wallet: 1,000 transactions in 2 minutes, on every kind of pool); a junk USDC
  launch (raised 0.01 USDC) 4. The only wallet on more than one new pool besides that router was the migration
  wallet itself. No platform buyer.
- **Volume (V, DefiLlama):** LaunchLab $12.4M a day in September, $7.0M Oct 1-16, $4.8M Oct 17-31, $7.6M Nov 1-5;
  bonk.fun's revenue $58k a day (pump.fun's ~$1M).
- **Carries over? No.** No buyer, and too few graduations.

### 2b. StonkFun

A LaunchLab platform whose coins are quoted in tokenized stocks, pre-IPO tokens, BTC, ZEC and SOL (R,
[Datawallet](https://www.datawallet.com/crypto/stonk-fun-explained), Sep 14). About 60% of revenue buys STONK on
Jupiter (DefiLlama's notes identify those swaps on-chain, R). Its "ecosystem burns" buy back the ten largest coins by
market cap "every few minutes", weighted by size, through "another program" (R; another source says the top 15).
That is a standing bid on coins that are already big, spread over time, not a bid on a coin at its graduation. Volume
fell from $32M a day in September to $2.3M Nov 1-5 (V, DefiLlama). **No.**

### 2c. Meteora Dynamic Bonding Curve (Bags, Jupiter Studio, Moonshot, Believe and others)

- **Program (V):** `dbcij3...` (last deployed Oct 16). Source: MeteoraAg/dynamic-bonding-curve at d231832 (release
  0.2.3, merged Nov 5). Endpoints: config creation, pool creation (SPL, Token-2022, transfer hook), swaps, fee claims
  (partner, creator, protocol), surplus and leftover withdrawals, and migrations to DAMM v1/v2. **No buyback.** The
  DAMM v2 pool opens at `config.migration_sqrt_price`, the curve's end price; at least 10% of the LP is locked on day
  1 (Meteora docs); a fixed 0.2% protocol migration fee. DAMM v2 pools can carry a decaying anti-sniper fee.
- **Who migrates (V, Meteora docs):** one keeper, `9rpVEL...`, migrates every eligible pool (quote raise of at least
  10 SOL / 750 USDC / ...); anyone can migrate manually.
- **Graduations (V, the probe's `dbc-partners`):** the keeper signed ~500 successful transactions a day (767 in 37
  h), and 20 of 20 sampled were migrations of different pools: **~250-500 graduations a day** (one or two keeper
  transactions each). But they are small: 18 of the 20 needed a raise of only 10.0-12.0 SOL (11.51 SOL on 7), one
  34.8 SOL, one another quote; pump.fun's need 85 SOL. The 20 came from at least 10 different partners (fee
  claimers), none with more than 3: no single big launchpad behind them.
- **After graduation (V, `signers dbc`, 6 graduations of Nov 5 18:25 - Nov 6 23:17):** the new DAMM v2 pools had
  857-1,475 transactions in their first 400 s on four of them (27-29 different fee payers in each sample of 30),
  73 and 87 on the other two (14 and 29 payers; on the first, one wallet paid 11 of 30, on that pool only). On two
  or more pools: the keeper itself (its migration) and `GQhp1m...`, a dust sniper (buys of ~0.0015 SOL in the first
  second of new DAMM v2 pools of every origin, 468 successful of 1,000 transactions in 16 h). No platform buyer.
- **The launchpads on it:** Jupiter Studio (V, docs: graduates at a 75,000 USDC market cap in meme mode; the same 1%
  fee on the curve and the pool forever, half to the creator, half to Jupiter; LP locked; "no buyback" by omission;
  $31 a day of fees). Bags (R: 1% creator royalty forever; $15k a day of fees). Believe (R: LAUNCHCOIN wound down in
  Oct 2025, founder sued in Mar 2026; $61 of fees in 30 days). Moonshot (R: $414 a day). Meteora's own MET buyback
  is funded by all its products (R).
- **Carries over? No.**

### 2d. Heaven, Boop

- **Heaven:** its own AMM; coins have a pool from the first second (no curve, no graduation); a launch tax that
  falls over 6 s; 100% of protocol fees buy and burn LIGHT (R: [The Block](https://www.theblock.co/post/368036),
  CoinMarketCap). DefiLlama: $89 of volume in the last 7 days. **No.**
- **Boop:** graduates at ~400 SOL market cap into Raydium; 5% of each graduate's supply goes to BOOP stakers (R): a
  known SELL flow after graduation, the opposite of what we need. DefiLlama: ~$0. **No.**

## 3. Other chains

None carries over without a new chain, wallet, execution path and cost model, so these were checked from docs only.

- **Flap.sh (BNB Chain, also X Layer, Monad, Robinhood Chain):** the second-biggest launchpad by fees ($526k a day,
  mostly coin taxes). Coins migrate to a PancakeSwap/Uniswap-v2-style pool once the curve's threshold (`dexThresh`;
  ~16 BNB per a third party, R) is reached. A tax coin keeps its tax in the token after graduation and **sells it
  into the main pool** once it passes a threshold (~50k-400k tokens, moved 1% after each sale by the price impact),
  on the next main-pool trade (V, [Flap docs](https://docs.flap.sh/flap/developers/basic-and-mechanism/flap-tax-token/tax-liquidation-mechanism)).
  A predictable seller, not a buyer.
- **four.meme (BNB Chain):** curve to PancakeSwap at ~18-24 BNB (sources disagree, R); X Mode (Oct 2025): fees start
  high in the first blocks and fall to 1%; the part above 1% is said to buy back and burn the coin after it graduates
  (R: CryptoSlate, a Binance FAQ that now returns "does not exist"). The only post-graduation buyback of the coin
  itself found anywhere, but its size depends on how much snipers paid, nobody publishes it, it isn't verified, and
  four.meme trades ~$0.5M a day. **Not worth a test.**
- **Pons V2 (Robinhood Chain):** constant-product curve, graduation inside the buy that finishes it (4.2 ETH per
  third parties, R) into a Uniswap v4 pool behind Pons's hook, LP locked forever; a 99% snipe tax decaying to 0 in
  5 s. A creator may turn on a buyback slice of the trading fee: it runs during fee sweeps (by Pons's operator), is
  skipped if liquidity is thin, and the tokens vest over 5 years (V, [Pons docs](https://docs.ponsfamily.com/v2)).
  Small, opt-in, at the operator's timing. Volume fell from $77M a day (Sep) to $4M (Nov 1-5).
- **Zora (Base):** content and creator coins in Uniswap v4; the hook collects the 1% fee on every swap and swaps it
  into the backing coin and ZORA inside the same swap (V, [Zora docs](https://docs.zora.co/coins/contracts/hook)): a
  small built-in sell. Sniper tax 99% decaying over 10 s. $3.4k a day.
- **Clanker (Base and others):** Uniswap v4; MEV modules (a sniper auction, fees from 80% to 5% over 30 s); creators
  earn LP fees; Clanker's 20% cut partly buys CLANKER (V: docs; R: DefiLlama's notes). No buyer of the coin.
- **Virtuals (Base and others):** curve to 42k VIRTUAL, then Uniswap; a 1% agent tax to creator and treasury (R).
  $1.8k a day.
- **SunPump (Tron):** SunSwap, LP burned; revenue buys SUN monthly (R). $16 a day of fees.

## 4. What would be worth a test

Nothing on another launchpad. The things that came closest:

- **four.meme X Mode's post-graduation burn:** the right kind of flow (a buyback of the coin, once, after graduation),
  but unverified, of unknown size, on another chain, on a launchpad trading ~$0.5M a day.
- **Pons's creator buybacks:** real but opt-in, small, at the operator's sweeps, on Robinhood Chain.
- **StonkFun's top-10 burns:** real but on established coins, every few minutes; no moment to front-run.

The one thing worth doing is on pump.fun itself, about BOOST's end (section 1c). Suggestions for the coordinator and
the owner (nothing built here; each is a small change to memebot/strategy/buyback_watch.py, report-only, no effect on
trading or the certification's fingerprint):

1. **A fixed floor in the buyback monitor:** alert when, of the last 20 boosted coins, k have their last agent buy
   before 312 s (the sale window's 306 s plus a margin), whatever the 7-day baseline says. Today that is 0 of 14.
   The relative band keeps its job; the floor catches slow steps like Nov 4's that the band absorbs.
2. **The agent's gap in slots next to its gap in seconds**, so a change in Solana's slot time can't be mistaken for a
   pump.fun change and vice versa (research/boost_rhythm_study.py does this by hand).
3. **Re-run research/boost_rhythm_study.py** (`--since <a week ago> --every 12`, ~15 minutes on the public RPC) after
   any "BOOST looks different" alert, and once a week until the home PC's monitor has a floor.
4. **The sale timing itself** (294-306 s on the agent's buy) was set on the old rhythm. If the end keeps moving
   earlier, the window will need to follow it; that is an outcome question for the existing registered process (a
   replay on blinded-safe data, or the shadow book's 240-360 s line), not for this study.

## 5. Method, sources, blinding

- **On-chain (V):** the public RPC, read-only, no keys, at most ~2 requests a second in total. Scripts:
  research/boost_monitor_calibrate.py (unchanged, --n 24), research/boost_rhythm_study.py (new: the agent's gaps in
  seconds and slots; one graduation every 12 h back to Oct 26, where a container restart stopped it, and every 3 h
  over Nov 3-4), research/launchpad_probe.py (new: LaunchLab's configs,
  migration wallets' rates, and the fee payers of new pools' first 400 s, for LaunchLab and Meteora DBC). Program
  deploy slots and the PumpSwap config: read with memebot/data/pumpswap_config.py's decoder.
- **Code and docs (V):** raydium-io/raydium-idl (raydium_launchpad.json v0.2.0), MeteoraAg/dynamic-bonding-curve
  (d231832, Nov 5), pump-fun/pump-public-docs (639b87f, Oct 13), @pump-fun/pump-sdk 4.2.0 and 4.3.1 from npm,
  docs.jup.ag, docs.meteora.ag, docs.flap.sh, docs.ponsfamily.com, docs.zora.co, clanker.gitbook.io.
- **Volumes and fees (V numbers, R definitions):** api.llama.fi overview/fees, overview/dexs and summary/dexs, read
  Nov 6 ~23:10 UTC.
- **Blinding:** mechanism only. For pump.fun coins: buy counts, gaps (seconds and slots), first and last buy times,
  SOL spent, signers, Mayhem flags, program slots, config fields. For other launchpads: configs, graduation counts,
  transaction counts and fee payers. No price, return or pool reserve of any coin was computed or printed (the
  LaunchLab probe reads a curve's state account but keeps only its raise, quote and platform; the DBC census reads
  only the pool's config key and the config's first 272 bytes); no journal or export was opened. Nothing for
  research/EXPOSURE_LOG.md.
