# pump.fun watch: Sep 15 - Oct 26, 2026 (read Oct 26, ~02:15 UTC)

V = VERIFIED (primary source or on-chain); R = REPORTED (secondary source).

## Changes by date

- **Sep 30:** PumpSwap keeps fees inside the pool, so `virtual_quote_reserves` can be negative. V: [tech channel #45](https://t.me/s/pump_tech_updates), [docs](https://github.com/pump-fun/pump-public-docs). The bot already reads it as signed (memebot/data/pool_price.py).
- **Oct 2, 15:47 UTC:** the Mayhem program was redeployed without notice. V: on-chain.
- **Oct 8:** curve v3 and PumpSwap v2 trades, multi-hop, fee sweeps, synthetic migration. V: #46. Already known (#286).
- **Oct 12, 17:40 UTC:** the fee program was redeployed (#310). V.
- **Oct 13:** depth-2 quote coins, and a referral `withdraw` in the fee program. V: #47, the channel's **latest post**.
- **Oct 14:** pump.fun says BOOST has injected $106M in about 3 months. No change or end date announced. R: [ChainCatcher](https://www.chaincatcher.com/en/article/2296127).
- **Oct 17:** a 0.45% fee (0.40% with a referral) on trades in pump.fun's web and mobile app. R: [TokenPost](https://www.tokenpost.com/news/business/33804).
- **Oct 17:** Hyperliquid perpetuals in the app, closed to US and **Ontario** users. R: [Bitcoin.com](https://news.bitcoin.com/featured/pump-fun-brings-hyperliquid-perps-to-its-meme-coin-empire/).
- **Oct 19, 14:20 UTC:** new SDKs (pump-sdk 4.2.0, pump-swap-sdk 2.2.0). They handle Token-2022 transfer fees on quote mints and append `quote_transfer_fee` to trade events. V: [npm](https://registry.npmjs.org/@pump-fun/pump-sdk) (IDL diff).
- **Oct 19, 17:47 UTC:** the **curve and PumpSwap programs were redeployed** (slots 458921440, 458921517), with no post and no docs commit. V: on-chain. That this shipped the transfer-fee change is my inference from the SDK timing.
- **Oct 22:** the official Developer API terms were updated (api.pump.fun/v1). Access needs approval and a key; limits are 2 requests/s and 50,000 a day. It serves social data only: "Market data (coin prices, trades, candles) is **not** part of this API today." V: [docs.pump.fun](https://docs.pump.fun/llms-full.txt).
- **Oct 24:** draft Stablecoin Regulations for issuers and payment providers, in force fall 2027. Nothing applies to individual traders. V: [Canada Gazette](https://gazette.gc.ca/rp-pr/p1/2026/2026-10-24/html/reg1-eng.html).

## State today

- **BOOST is on:** boost_enabled=1, buyback 5,000 bps, boost authority `HTVZVEQ…iy2S5r`. V.
- **Three coins graduated today (01:13-01:25 UTC):** each got 17.5845 SOL in 28-30 buys, the first 2-7 s after the boost started, then one every 12 s, the last at 333-355 s, all by HTVZ. All 9 boosted coins sampled were SOL-quoted and not Mayhem. V.
- **The buyback ran all day on Oct 24 and Oct 25:** 18,822 and 17,149 successful buys, a longest gap of 12 minutes, so **about 650 and 590 boosted graduations** (buys divided by ~29). V for the counts; the coin numbers are estimates.
- **Fees unchanged:** the curve 1.25% (0.95 protocol + 0.30 creator); PumpSwap 1.25% below a 420 SOL market cap and 1.20% up to 1,470 SOL, as in memebot/risk/costs.py. Custom creator fees are ignored on SOL coins. V.
- **Access from this cloud server, 02:05 UTC:** pump.fun, frontend-api-v3, swap-api and advanced-api-v2 answer 403 "Just a moment..."; api.pump.fun answers normally. V. **Home connections: unknown.** I found no public report either way.
- **Competition**, launchpad revenue over 30 / 7 days. R: [DefiLlama](https://api.llama.fi/overview/fees?dataType=dailyRevenue).
  - pump.fun $45.3M / $8.65M: about 74% / 85% of launchpad revenue;
  - StonkFun $10.1M / $0.82M;
  - BONK.fun $2.28M / $0.28M;
  - LaunchLab $0.89M and Meteora DBC $0.55M over 30 days.
  - StonkFun and bonk.fun fell 85-90% since late September; pump.fun held $1.4-1.7M a day. I found no October data on launch or graduation shares.
- **Graduations:** about 730 a day over Oct 10-12. R: [dev.to](https://dev.to/launchtape/what-2193-pumpfun-graduations-did-in-their-first-10-minutes-and-what-it-means-for-your-bot-4f70).
- **US lawsuit:** Aguilar v. Baton Corp (SDNY 1:25-cv-00880) is still open. R.

## Risks, ranked

1. **Losing pump.fun's web APIs at home (high).** The board, trades and candles are all behind Cloudflare, and the official API has no market data to replace them.
   - Monitor: `memebot net-check`, the "no BOOST triggers" email, the `scan_source: board` counts.
   - **Action before the update:** run net-check and confirm triggers since Oct 22. If home is blocked too, finding coins on-chain (curve accounts or program logs over Helius) would need building.
2. **Unannounced program upgrades (medium; one on Oct 19).**
   - Monitor: the hourly program-slot watch against the slots above (fees: 456132171).
   - **Action:** confirm the home PC alerted on Oct 19. Re-run `research/live_rehearsal.py` in both modes before any live trade. Paper is unaffected: the bot decodes no trade events and already reads version-1 transactions.
3. **BOOST changed or ended (high impact, no sign yet).** The admin can switch it off at any time.
   - Monitor: boost_enabled, buyback_bps and boost_authority (memebot/data/pumpswap_config.py already decodes them); the 17.5845 SOL a coin; HTVZ's ~12 s rhythm; the last buy landing after 306 s.
   - No action.
4. **Fee changes (low).** Watch the FeeConfig accounts `8Wf5…VwTt` (curve) and `5PHi…aTjx` (PumpSwap).
5. **Competition (low).** Check DefiLlama weekly.
6. **Canadian regulation (low).** Nothing new applies to self-custody memecoin trading. Ontario is shut out of perpetuals only, and the app fee shouldn't touch the bot's Jupiter route (R).

## Outcome-data disclosure

I computed no outcomes for coins that graduated on or after Oct 17, and I didn't print or use the pool reserves in the boost events. One search summary relayed a qualitative Oct 22 third-party claim, with no numbers, that PumpSwap graduations get a post-migration price pop. I didn't use it; it may deserve an EXPOSURE_LOG line.
