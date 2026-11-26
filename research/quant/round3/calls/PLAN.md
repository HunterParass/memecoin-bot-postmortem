# Following public call channels: the plan, fixed before any call was scored (Nov 26, 2026)

The owner (Nov 24): "if we can find any niche trading groups (public) there is a chance we could actually join the
big leagues". The question: do a public memecoin call channel's calls make money for a FOLLOWER who buys when the post
appears, after realistic delays and costs? The hypothesis to beat: the channel's owners buy first and followers are
their exit liquidity.

Written before any price was read for any call. Nothing below changes after scoring starts; anything added later is
marked as added, with the reason.

## Ethics (the owner's line)

Public channels only, read through their public web preview (https://t.me/s/<channel>); no login, no joining, no
posting, no DMs, no private groups. One page every 4-5.5 s. No pump-countdown or "cabal" channels. Raw pages stay in
a scratch folder; the repo gets mints, times, channel names and counts only.

## Blinding

Outcomes (prices, returns, graduation) are computed only for calls posted Aug 10 - Oct 16, 2026 (UTC). The data packs
end Oct 16; the code drops later calls before any price is read. Later calls are counted, never priced.

## The channels (chosen by how they were found, before any scoring)

1. `ciagacallouts`: the owner's TikTok channel (~3.6K subscribers).
2. Found through search results of public t.me pages: `SIGNALCALLS`, `NeoCallss`, `GemsofRa`.
3. Found in lists and scraper examples: `SolanaPumpsignals` (an automated signal feed).
4. `csolbix`: a public relay that reposts calls from callers on X and Telegram.
5. Guessed common names that turned out to be live caller channels: `gabbenscalls`, `BagCalls`, `MarkGems`,
   `solanacalls`.

Probed and dropped before scoring, for reasons that have nothing to do with results: `Cabal777xbt` (now a music-bot
spam channel), `solbixsignal` (stopped in March), `Pumpfun_alerts` (stopped in January), and handles with no public
preview (`MemeCoinDaily`, `gmgnsignals`, `SolanaDegenHB`, `GoatGems`, `TheYamatoX`, `Callsi`, `ThecallerX`, `poisonex`,
`lolotheg`, `Michaeldjoubert`, `PumpfunCalls`, `WhaleBuyBotSol`, `cryptoyasta`), and `SpartanCalls` (dead since 2023).

## What counts as a call

A post that names a Solana address (base58, 32 bytes) in its text or in a trading-site link. The first post in a
channel that names an address is the call; later mentions are repeats (counted apart). A post naming more than 3
addresses is a list, not a call (counted apart). An address is matched to a coin in the data as the mint itself, the
coin's PumpSwap pool, or its pump.fun bonding curve (a dexscreener link names a pair, not always the mint).

## Prices (the research packs)

The old pack (Aug 10 - Oct 6) and the fresh pack (Oct 7 - 16), combined; qlab with QLAB_HOLDOUT_FROM=2099-12-31
and QLAB_FINAL_EXAM=1 (only to open Oct 7 - 16; nothing after Oct 16 exists in the files). Curve trades (each
trade's price after it) and PumpSwap swaps on the chain's clock (`pools(clock="chain")`, price = SOL over tokens).

The packs hold only coins that crossed 60% of the curve: their curve trades from 15 minutes before that to 245 minutes
after their first 85%, and their pool from graduation to 15 minutes after it. A price at time t is known only inside
those windows (before graduation: a curve trade in the window at or before t; from graduation to 15 min after it: the
last swap at or before t, or the curve's last price before the pool's first swap). A call whose buy or sale falls
outside is counted as not covered, per horizon. A call on a coin that isn't in the packs (not pump.fun, never at 60%,
or outside Aug 10 - Oct 16) is counted and left out.

## The follower's trade

- **Buy** at the post time + 5 s, + 15 s and + 30 s, at the last trade's price at or before that moment (the real
  market then, other followers' buys included).
- **Sell** at the buy + 1, + 5, + 30, + 60 minutes and + 24 hours, at the last price at or before that moment.
- **One sale rule, fixed now:** "half at 2x": sell half at the first trade at 2x the buy price or more within 60
  minutes, the rest at + 60 minutes (all at + 60 minutes if 2x never comes); one more sale's fee when split.
- **Costs** (the audited model at a 0.05 SOL stake, `SideCosts.realistic`): curve buy 1.333%, pool buy 1.309% (the
  pool's fee side, as for a sale), curve sale 1.333%, pool sale 1.309%, fixed 0.44% a round trip, an extra sale
  0.21%. About 3.1 points a round trip. The venue follows the time: the curve before graduation, the pool after.

## What gets reported

Per channel and pooled: posts, calls in the window, covered calls; the follower's mean and median net % a call with a
90% interval from resampling whole days; the mean without the top 1%; the share that lost 50% or more; 5 s vs 15 s vs
30 s; how much the price rose in the 1, 5 and 15 minutes before the post; an insider's trade (buy 5 minutes before the
post, sell 1 or 5 minutes after it) on the same calls; whether wallets that bought in the 30 minutes before the post
sold into the 5 minutes after it. And the calls on coins today's BOOST rule's look bought (pre-Oct 17), beside the rest.

## Variants and the bar

3 delays x 5 exits + 1 rule = 18 variants a channel, 10 channels: 180 tries. A channel "stands out" only if, at the
5 s delay and the 5-minute or "half at 2x" exit, its mean is above 0 with P(mean <= 0) under 0.05 / 180 by the day
resampling, its mean without the top 1% is above 0, and it has 30 or more covered calls. Even then it is in-sample:
the next step would be a registered forward paper test, the owner's decision.
