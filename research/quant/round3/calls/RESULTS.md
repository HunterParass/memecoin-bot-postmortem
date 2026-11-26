# Following public call channels: does a follower make money? (Nov 26, 2026)

## The answer

1. **No.** A follower who bought 5 seconds after the post lost money after costs. Selling 5 minutes later averaged
   **-1.9% a call** (90%: -4.6 to +0.9; median -3.1%) over 1,341 calls from 8 channels, Aug 10 - Oct 16. Holding
   longer was much worse: **-26% at 60 minutes** (median -43%), **-51% at 24 hours** (median -91%, 77% of calls lost
   half or more). The rule fixed in advance (sell half at 2x) made -19%.
2. **Someone was in first.** The price had already risen a median **+17% in the 5 minutes before the post** (mean
   +47%). A trader who bought 5 minutes before the post and sold 5 minutes after it made **+50% a call** (median
   +12.5%). Wallets that first bought in the 15 minutes before the post ended +11%; wallets that first bought in the
   5 minutes after it ended -7%, and the late group did worse on 76% of calls. The followers were the exit.
3. **No channel stands out.** The best-looking (`gabbenscalls`, 21 priced calls, +18.7% at 5 minutes) rests on two
   calls: its median is -3.0%, without its best call it is +4.8%, and P(mean <= 0) is 0.16 against the 0.0003 the
   bar needed. Waiting 30 s instead of 5 s cost another 2 points. No forward test is proposed.

What it means for the owner: these channels don't hand followers an edge. Their calls come after the move. The
money in a call goes to whoever bought before the post, and a bot reading the post 5 s later is already late.
"Joining the big leagues" this way would mean being the exit liquidity.

## How it was done

1. **Channels.** Ten public Solana memecoin call channels, read only through their public web preview
   (`https://t.me/s/<channel>`): no login, no joining, no posting, a page every 4-5.5 s. They were picked by how
   they were found, before any call was scored (PLAN.md): the channel from the owner's TikTok link (`ciagacallouts`); three from
   search results of public t.me pages; an automated signal feed from a scraper's example list; a public relay that
   reposts other callers' calls (`csolbix`); and four common names that turned out to be live channels. About twenty
   other handles were probed and dropped before scoring (dead, spam, or no public preview).
2. **Calls.** Every post back to Aug 10 was paged (about 15,000 visible posts). A call is a channel's first post
   naming a coin: a Solana address in the text or in a trading link, matched to the coin by its mint, its pool or
   its pump.fun curve. Only mints, times and channel names were kept; the raw pages stayed in a scratch folder.
3. **Prices.** The research packs keep a coin's pool for its first 15 minutes only, so they could price only 302
   of the 1,750 calls (17%). Prices came instead from the same free public sources the packs were made from, read
   only around each call: every pump.fun curve trade and PumpSwap swap of the called coin from 15 minutes before
   the post to 61 minutes after it, and in the 6 hours before the post + 24 h (Slinky21's dataset to Oct 7,
   streppy's from Oct 8; ~345 GB read and deleted; nothing on or after Oct 17 was opened).
4. **The follower.** Buys at the post + 5 s, + 15 s or + 30 s at the last trade's price then (other followers'
   buys are already in that price). Sells 1, 5, 30 or 60 minutes or 24 hours later, or by the one rule fixed in
   advance: half at 2x within the hour, the rest at 60 minutes. Audited costs at a 0.05 SOL stake: ~3.1 points a
   round trip (curve buy or sale 1.33%, pool 1.31%, fixed 0.44%). The 90% intervals resample whole days.
5. **Insiders.** How far the price rose before the post; an "insider" who bought 1 or 5 minutes before the post
   and sold 1 or 5 minutes after it; the wallets that first bought in the 15 minutes before the post against those
   that first bought in the 5 minutes after it.

### Channels

| Channel | Subscribers | Visible posts (paged span) | Post ids missing | Posts a day | Posts with an address | Calls Aug 10 - Oct 16 | On pump.fun coins with trades |
|---|---|---|---|---|---|---|---|
| BagCalls | 52K | 778 (2026-08-08 to 2026-11-26) | 3% | 7.03 | 31 | 15 | 7 |
| GemsofRa | 17.5K | 595 (2026-08-09 to 2026-11-22) | 2% | 5.67 | 18 | 4 | 3 |
| MarkGems | 11K | 160 (2026-07-31 to 2026-11-14) | 5% | 1.51 | 5 | 1 | 1 |
| NeoCallss | 17.5K | 218 (2026-08-04 to 2026-11-26) | 6% | 1.92 | 10 | 2 | 1 |
| SIGNALCALLS | 37.8K | 5604 (2026-08-09 to 2026-11-26) | 8% | 51.57 | 370 | 185 | 79 |
| SolanaPumpsignals | 670 | 500 (2026-08-09 to 2026-10-18) | 0% | 7.13 | 500 | 512 | 434 |
| ciagacallouts | 3.58K | 55 (2026-07-24 to 2026-11-26) | 98% | 0.44 | 20 | 8 | 7 |
| csolbix | 37.4K | 2140 (2026-08-09 to 2026-11-26) | 2% | 19.63 | 1728 | 980 | 863 |
| gabbenscalls | 10.8K | 4956 (2026-08-08 to 2026-11-25) | 1% | 45.42 | 104 | 43 | 24 |
| solanacalls | 7.82K | 40 (2026-02-03 to 2026-09-20) | 36% | 0.17 | 0 | 0 | 0 |

Notes on the channels:
- `ciagacallouts` (from the owner's TikTok link) shows 55 posts but its post numbers run to 2,980: **98% of its posts are gone**
  (deleted). What a visitor sees is what it chose to keep. Its buy links also carry a referral tag (`r=...`), which
  on such trading apps usually pays the poster a share of followers' fees.
- `SolanaPumpsignals` is an automated "FDV surge" feed (670 subscribers, stopped Oct 18). `csolbix` is a relay of
  other callers. Both post after a price surge by design; together they are 1,226 of the 1,341 priced calls.
- The human channels (`SIGNALCALLS`, `gabbenscalls`, `BagCalls`, `GemsofRa`, `NeoCallss`, `MarkGems`) mostly chat;
  few posts carry an address. `solanacalls` had none in the window.
- 331 calls had no trade to price: a coin from another launchpad, a pool elsewhere, a coin that had left pump.fun's
  venues before Aug 10, or an address that wasn't a coin.

## The follower, per channel

### Compact: buy at the post + 5 s, mean net % a call (median), by sale

| Channel | Calls priced | 1 min | 5 min (90%) | 30 min | 60 min | 24 h | half at 2x |
|---|---|---|---|---|---|---|---|
| BagCalls | 7 | -3.0 (-4.4) | -5.3 (-13.2 to +1.3), median -3.9 | +9.0 (-2.7) | -11.7 (-5.8) | -53.5 (-65.8) (n 6) | -8.7 (-5.8) |
| GemsofRa | 3 | +0.4 (-1.4) | -8.3 (-17.9 to +1.2), median -1.7 | -3.4 (-5.4) | -7.8 (-1.7) | -39.5 (-16.6) (n 3) | -7.8 (-1.7) |
| MarkGems | 0 | - | - | - | - | - (n 0) | - |
| NeoCallss | 1 | -4.6 (-4.6) | -17.5 (-17.5 to -17.5), median -17.5 | -35.4 (-35.4) | -63.6 (-63.6) | -84.1 (-84.1) (n 1) | -63.6 (-63.6) |
| SIGNALCALLS | 76 | -0.6 (-3.0) | +0.4 (-3.4 to +4.8), median -4.2 | -8.4 (-9.2) | -16.1 (-11.6) | -37.1 (-47.1) (n 72) | -13.0 (-10.3) |
| SolanaPumpsignals | 424 | -4.0 (-2.9) | -6.7 (-10.0 to -3.6), median -2.5 | -17.4 (-14.7) | -27.6 (-45.1) | -66.7 (-98.9) (n 211) | -24.5 (-26.6) |
| ciagacallouts | 7 | -6.0 (-4.5) | -0.6 (-8.4 to +8.1), median -3.9 | +8.2 (+7.2) | +0.8 (-6.6) | -33.0 (-64.8) (n 7) | +4.0 (-6.6) |
| csolbix | 802 | -0.8 (-3.0) | -0.0 (-4.1 to +4.1), median -3.1 | -19.1 (-31.3) | -27.3 (-52.4) | -49.3 (-88.0) (n 599) | -18.3 (-19.8) |
| gabbenscalls | 21 | +3.9 (+1.9) | +18.7 (-10.2 to +55.9), median -3.0 | +62.1 (-18.6) | +19.3 (-46.3) | -14.4 (-74.9) (n 19) | +13.1 (-16.1) |
| POOLED | 1341 | -1.7 (-3.0) | -1.9 (-4.6 to +0.9), median -3.1 | -16.4 (-20.4) | -25.8 (-42.7) | -51.5 (-91.1) (n 918) | -19.3 (-19.7) |

The calls were mostly on coins that had already graduated (1,253 of the 1,419 calls with trades were in the pool;
a median 36 minutes after graduation, at a median market cap of ~1,370 SOL, about 3x the graduation's). 40% were
up after 5 minutes, 24% after an hour; 23% touched 2x within the hour, but the rest fell further.

### Delay, on the same calls (pooled)

| Sale | Delay | Calls | Mean (90%) | Median | Mean w/o top 1% | Lost 50%+ | P(mean<=0) |
|---|---|---|---|---|---|---|---|
| 1m | 5 s | 1342 | -1.7 (-2.6 to -0.8) | -3.0 | -2.7 | 26 (2%) | 1.000 |
| 1m | 15 s | 1342 | -2.7 (-3.5 to -1.9) | -3.0 | -3.8 | 35 (3%) | 1.000 |
| 1m | 30 s | 1342 | -3.3 (-4.3 to -2.3) | -3.0 | -4.3 | 39 (3%) | 1.000 |
| 5m | 5 s | 1341 | -1.9 (-4.6 to +0.9) | -3.1 | -4.7 | 139 (10%) | 0.865 |
| 5m | 15 s | 1341 | -2.9 (-5.5 to -0.3) | -3.1 | -5.7 | 141 (10%) | 0.973 |
| 5m | 30 s | 1341 | -3.9 (-6.3 to -1.5) | -3.1 | -6.7 | 148 (11%) | 0.998 |
| 30m | 5 s | 1340 | -16.4 (-22.1 to -9.9) | -20.4 | -24.1 | 478 (36%) | 1.000 |
| 30m | 15 s | 1340 | -17.6 (-22.8 to -11.9) | -20.3 | -24.5 | 481 (36%) | 1.000 |
| 30m | 30 s | 1340 | -17.6 (-23.3 to -10.9) | -21.6 | -25.2 | 481 (36%) | 1.000 |
| half2x | 5 s | 1336 | -19.3 (-23.3 to -15.2) | -19.7 | -24.8 | 501 (38%) | 1.000 |
| half2x | 15 s | 1336 | -20.6 (-24.4 to -16.6) | -20.6 | -25.5 | 507 (38%) | 1.000 |
| half2x | 30 s | 1336 | -20.5 (-24.6 to -16.2) | -20.2 | -25.6 | 509 (38%) | 1.000 |

Waiting costs about 1.5-2 points from 5 s to 30 s at the short sales. At 30 minutes and later the delay hardly
matters: by then the coin's fall dominates.

## Were insiders in first?

### Before the post (pooled; gross % rise to the post) and an insider's trade (net %)

| Measure | Calls | Mean (90%) | Median | Mean w/o top 1% |
|---|---|---|---|---|
| price rise in the 1m before the post (gross) | 1293 | +9.1 (+7.5 to +10.7) | +2.6 | +7.5 |
| price rise in the 5m before the post (gross) | 1121 | +46.8 (+39.8 to +54.0) | +17.1 | +36.8 |
| price rise in the 15m before the post (gross) | 843 | +145.3 (+114.2 to +182.3) | +38.5 | +97.6 |
| insider: buy 5m before, sell 1m after (net) | 1121 | +45.6 (+38.1 to +53.5) | +14.1 | +34.9 |
| insider: buy 5m before, sell 5m after (net) | 1120 | +49.7 (+40.7 to +59.4) | +12.5 | +35.3 |
| insider: buy 1m before, sell 1m after (net) | 1293 | +7.4 (+5.3 to +9.6) | +0.4 | +5.5 |
| insider: buy 1m before, sell 5m after (net) | 1292 | +7.5 (+4.1 to +10.9) | -0.1 | +3.9 |
| follower: buy 5 s after, sell 5 min after (net) | 1341 | -1.9 (-4.6 to +0.9) | -3.1 | -4.7 |

Wallets, on 1272 calls: those that first bought in the 15 min before the post (946,926 wallet-calls, 2,046,545 SOL
in) ended +11.3% by the post + 60 min (median call -1.1%); those that first bought in the 5 min after (341,628,
560,661 SOL) ended -7.3% (median call -12.8%). The earlier group did better on 962 of 1272 calls; both had sold a
median 80% / 78% of their tokens by then.

### Per channel: rise in the 5 min before, and the 5-min insider

| Channel | Calls | Rise 5 min before: mean (90%) | median | Insider 5m->5m: mean (90%) | median |
|---|---|---|---|---|---|
| BagCalls | 7 | +22.4 (+2.6 to +45.0) | +12.3 | +10.6 (-5.3 to +35.1) | +0.2 |
| GemsofRa | 3 | +3.5 (-7.7 to +14.7) | -7.5 | -5.6 (-22.5 to +11.3) | -5.1 |
| NeoCallss | 1 | -11.9 (-11.9 to -11.9) | -11.9 | -31.6 (-31.6 to -31.6) | -31.6 |
| SIGNALCALLS | 76 | +0.4 (-2.5 to +3.2) | -1.0 | -0.7 (-4.5 to +3.1) | -3.7 |
| SolanaPumpsignals | 416 | +15.4 (+12.9 to +17.8) | +12.4 | +8.8 (+3.9 to +13.6) | +7.4 |
| ciagacallouts | 7 | +0.7 (-7.1 to +10.2) | -0.9 | -1.1 (-4.4 to +2.7) | -3.0 |
| csolbix | 596 | +73.5 (+62.8 to +84.9) | +36.4 | +82.3 (+67.8 to +98.4) | +25.4 |
| gabbenscalls | 15 | +138.8 (+75.5 to +207.2) | +85.2 | +199.4 (+108.1 to +290.3) | +133.7 |
| POOLED | 1121 | +46.8 (+39.8 to +54.0) | +17.1 | +49.7 (+40.7 to +59.4) | +12.5 |

- Read with care: "insider" here means anyone who traded before the post. The automated feed and the relay post
  after a surge by design, so for them the rise before the post is the trigger, not proof of a plan. For the human
  channels it is mixed: `gabbenscalls` posts in the middle of a coin's graduation run (a median +85% in the 5
  minutes before), `BagCalls` after a rise (+12% median), `SIGNALCALLS` and `ciagacallouts` on flat prices.
- The wallet totals are dominated by trading bots (millions of SOL of round trips in busy pools). The medians a call
  say the same as the totals: the earlier buyers did better.

## Calls on coins today's BOOST rule bought (pre-Oct 17 only)

### BOOST look bought

| Channel | Calls on coins the look bought | Called before the look | Follower 5 s -> 5 min on them | the rest |
|---|---|---|---|---|
| BagCalls | 2 | 0 | -16.9 (-29.8 to -3.9), n 2 | -0.7 (-6.7 to +4.5), n 5 |
| GemsofRa | 0 | 0 | - (- to -), n 0 | -8.3 (-17.9 to +1.2), n 3 |
| MarkGems | 0 | 0 | - (- to -), n 0 | - (- to -), n 0 |
| NeoCallss | 1 | 0 | -17.5 (-17.5 to -17.5), n 1 | - (- to -), n 0 |
| SIGNALCALLS | 15 | 0 | -2.6 (-9.1 to +4.7), n 15 | +1.2 (-3.2 to +6.2), n 61 |
| SolanaPumpsignals | 29 | 0 | -7.4 (-15.6 to +0.1), n 29 | -6.6 (-10.3 to -3.3), n 395 |
| ciagacallouts | 2 | 0 | -4.4 (-4.9 to -3.9), n 2 | +0.9 (-9.6 to +11.9), n 5 |
| csolbix | 155 | 8 | -0.6 (-6.3 to +5.4), n 151 | +0.1 (-4.5 to +4.7), n 651 |
| gabbenscalls | 2 | 1 | +147.1 (-1.2 to +295.4), n 2 | +5.1 (-19.3 to +33.5), n 19 |
| POOLED | 206 | 9 | -0.5 (-5.3 to +5.0), n 202 | -2.1 (-5.1 to +0.8), n 1139 |

- 206 calls were on coins the bot's look bought; only 9 came before the bot's look. A median 83 minutes after
  graduation, 82% of them after the rule's ~300 s sale. So the channels call the rule's coins long after the rule
  is out, and a follower of those calls did no better than on the rest (-0.5% vs -2.1% at 5 minutes, both
  intervals across 0).

## Honesty

- **Tried:** 10 channels (plus ~20 handles dropped before scoring for having no usable preview), 18 variants a
  channel (3 delays x 5 sales + the rule): 180 in all. The bar, fixed first: P(mean <= 0) under 0.05 / 180 at the
  5 s buy, a mean without the top 1% above 0 and 30+ calls. Nothing came close.
- **Not out of sample.** The channels were chosen before scoring, but this is one look at one period. A channel that
  looks best here is the one most likely to be a fluke.
- **Survivorship flatters the channels.** Only posts still up today are seen, and one channel deleted 98% of its
  posts. Deleted losers would make the true results worse.
- **Changes after the plan** (PLAN.md's amendment). Before any return was computed: the price source (the packs
  can't price calls) and one call a coin a channel. After a debug run on 5 channels' first 23 priced calls, before
  the full run: two data fixes (swap legs without SOL and the coin; isolated broken rows, which gave returns of a
  billion percent), the 24 h window widened from 30 minutes to 6 hours (dead coins dropped out of the 24 h line,
  flattering it), and the 15-minute rise read from the window's first minute. After the full run: "without the best
  call" added as a check for channels under 100 calls (a top 1% of under 100 calls is no call at all). None changes
  the answer.

## Limits

- Prices are trades' prices: a pool swap's SOL over its tokens includes PumpSwap's ~1.25% fee on one side. At mid
  prices (that fee taken out) the follower's 5-minute result is -1.8% instead of -1.9%: no change.
- The follower's fill is the last trade's price. A slow wallet, a failed transaction or a front-runner would make
  real fills worse, never better. At 0.05 SOL our own impact is small in these pools.
- A call whose moment falls where no trade is known is left out (24 h: 918 of 1,341 priced; dead coins that stopped
  trading for 6 hours drop out, which flatters the 24 h line).
- Telegram's post time is to the second. The chain's block times are to the second; the old source's pool swaps
  were moved from its receive clock to their blocks' times.
- The insider and wallet measures can't tell the channels' owners from bots or other early traders.

## A forward test?

Not proposed. No channel stands out, and the one that looks best calls too rarely to test: `gabbenscalls` had 24
calls with trades in 68 days, so 100 calls would take about 9 months. If the owner still wants one, the cheap form
is a recorder that reads the channel's public preview every 30 s (no login), notes each new mint and its post time,
and paper-buys at first sight + 5 s with the 5-minute sale: registered first, read at 100 calls, the same bar.

## Exposure

None of the BOOST rule's outcomes after Oct 17 were computed or seen. Reading the previews did show the channels'
own public claims about coins they called after Oct 17 ("gave us a 10x"); logged in research/EXPOSURE_LOG.md
(Nov 26). Nothing was designed from them.

## Files

- `PLAN.md`: the plan, fixed before scoring, and its amendment.
- `fetch_preview.py` (the pager), `parse_calls.py` (posts to calls: mints, times, channel names), `fetch_prices.py`
  (the called coins' trades around each call), `score_calls.py` (the follower, the insiders, the wallets),
  `report_calls.py` (this file's tables, from `results.json`).
- `calls.csv`: every address each channel named (channel, post id, time, address, repeat flag, where in the post);
  no post text. The previews change (posts get deleted), so this is the record of what was seen on Nov 26.
- `results.json`: the counts and every number above, per channel and pooled (no per-call returns).

Rerun (about 2 hours, mostly downloads):

    S=<scratch>
    python research/quant/round3/calls/fetch_preview.py ciagacallouts SIGNALCALLS NeoCallss GemsofRa \
        SolanaPumpsignals csolbix gabbenscalls BagCalls MarkGems solanacalls --out $S/raw --sleep 4
    python research/quant/round3/calls/parse_calls.py --raw $S/raw --out $S/calls.csv --summary $S/summary.json
    python research/quant/round3/calls/fetch_prices.py --calls $S/calls.csv --pack /home/user/claudebot-data \
        --fresh /home/user/claudebot-data-fresh --out $S/prices
    QLAB_DATA=/home/user/claudebot-data-combined QLAB_HOLDOUT_FROM=2099-12-31 QLAB_FINAL_EXAM=1 \
        python research/quant/round3/calls/score_calls.py --prices $S/prices --rows $S/rows.parquet \
        --out research/quant/round3/calls/results.json --channels $S/summary.json
    python research/quant/round3/calls/report_calls.py research/quant/round3/calls/results.json
