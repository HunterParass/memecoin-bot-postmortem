# How long will BOOST last, and what does the bot do the day it changes? (Nov 8, 2026)

## In plain English

1. **BOOST is still running as it was on Nov 4** (checked on-chain Nov 5-8: ~500 boosted graduations a day, 17.58 SOL
   each, a buy every 11.0 s, the last at ~322 s, the switch on). pump.fun has said nothing about it since Oct 14.
2. **It buys back about US$0.9M of coins a day (~6,400 SOL into SOL-paired coins at today's US$89 SOL, plus the
   USDC/PUMP-paired coins' share), about the same as pump.fun's whole daily revenue (US$0.8-1.2M). But it costs
   pump.fun nothing in cash:** the money is each coin's own raise (20.69% of the
   85 SOL), redirected from a locked pool into buys and burns. So BOOST won't end because pump.fun "runs out of money".
   It ends, shrinks or changes only by a product decision.
3. **About 6 in 10 boosted coins are farmed** (14 of 22 here, 21 of 39 on Nov 6: created, bought out and migrated inside
   one block). Roughly 3,700-4,100 SOL of BOOST a day (US$0.33-0.37M) goes into farmers' pools. That is what
   pump.fun is most likely to fix, and fixing it would most likely leave the bot's (organic) coins alone.
4. **pump.fun's track record:** of 6 trader-facing features launched since Nov 2025, 2 were cut (Tokenized Agents at
   3.5 months, Cashback at 7) and BOOST itself was retimed once (Nov 4), unannounced. Crude odds from that record:
   roughly 1 in 3 that BOOST is cut or changed materially within 6 months (very wide: 1 in 10 to 2 in 3).
5. **The likeliest change is another retiming, then an anti-farm rule, then a smaller BOOST; the end of BOOST is
   least likely in the next months but the most damaging.** The bot catches every one of them within ~1 h on-chain,
   but only the on-chain switch pauses buys by itself. Everything else is a message to you.
6. **Built today (alerts only, no trading change, fingerprint unchanged):** the buyback monitor now also watches the
   gaps' spread (randomized timing), the SOL still unspent when our sale window opens at 294 s (today 2.2 SOL; alert
   under 1 SOL), and, when coins stop being boosted, whether they were farmed (anti-farm rule) or organic (the end).
   Plus a reader of pump.fun's developer channel, where its program changes are announced 1-7 days ahead.
7. **What to do:** nothing today. Read section 6 (the contingency table) once, so the day an alert comes you know
   which row you're in. Decide the one open question: should the bot pause its buys by itself when the monitor sees
   nothing boosted any more (section 7), as it already does when the switch goes off?

VERIFIED = read from the chain (research/boost_future_probe.py, public RPC, read-only) or a primary source; REPORTED =
a third party's figure. Mechanism data only (counts, amounts, timings, signatures): no price, return or BOOST-rule
outcome was read; nothing to log in research/EXPOSURE_LOG.md.

## 1. BOOST's economics from the chain (VERIFIED, Nov 5-8)

**What was read.** The boost authority's (HTVZ…) transactions over the last 3 days (one `getSignaturesForAddress`
page at a time, 48 pages), and 30 of its buys spread evenly over the window, each followed to its coin: the boost
vault's transactions (buys, timing, the SOL left when our sale window opens), the last buy's size, and the coin's
curve before the migration (farmed or not, crowd_watch's rule: fewer than 20 transactions in all).

| | Nov 6 (24 h) | Nov 7 (24 h) | Oct 24 / Oct 25 (research/PUMPFUN_WATCH_OCT26.md) |
|---|---|---|---|
| successful agent buys | 14,604 | 14,641 | 18,822 / 17,149 |
| failed agent transactions | 749 | 597 | - |
| buys a coin (this sample's median) | 29 | 29 | ~29 |
| **boosted graduations a day** | **~500** | **~505** | ~650 / ~590 |
| busiest hours (UTC) | 14-21 h: 750-920 buys/h | | |
| quietest hours (UTC) | 05-12 h: 290-480 buys/h | | |

- **Boosted graduations fell ~20% from late October to Nov 6-7** (~620 to ~500 a day). pump.fun's daily revenue fell
  the same way (DefiLlama: US$1.4-1.56M a day on Oct 18-20, US$0.78-1.24M on Nov 1-7; REPORTED).
- **Of the 30 buys followed, 8 (27%, ~14-46%) were on pools not quoted in SOL** (USDC- or PUMP-paired coins get the same
  buyback in their own quote; research/QUOTE_COINS_BOOST_OCT26.md). So of ~500 boosted coins a day, ~360-370 are
  SOL-paired: **~6,400 SOL a day** of SOL buybacks (17.5845 × ~365), plus ~135 other-quote buybacks (~US$2,500 each if
  USDC: ~US$0.3M). **In all ~US$0.9M a day at US$89 a SOL** (DefiLlama's price Nov 8 ~02:30 UTC). pump.fun's own
  "US$106M re-injected in ~3 months" (Oct 14, Odaily, REPORTED) is US$1.25M a day at the SOL prices of then: the
  same order.
- **Where the money comes from.** The migration moves 20.69% of the coin's 85 SOL raise into the boost vault instead of
  the pool; the pool's price is set as if the SOL were there (the "virtual quote reserves" of Jul 21, pump.fun's
  developer channel #43-44, VERIFIED), and the agent then spends it into the pool over ~5 minutes, burning what it
  buys. Before BOOST that fifth sat in a locked LP position. **pump.fun's cash cost: zero.** Its only costs are the
  thinner pool for five minutes and the optics when the buyback is farmed.
- **Against pump.fun's revenue:** US$7.22M in the last 7 days (US$1.03M a day; DefiLlama `summary/fees/pump.fun`,
  dailyRevenue, REPORTED). The PUMP buyback takes half of net revenue (REPORTED, ~US$0.5M a day; ~US$5M in the week
  of Nov 3-6 per research/LAUNCHPADS_NOV06.md). BOOST's daily buying is about the size of either, but it isn't
  pump.fun's money.

### 1a. Farmed coins

| 22 boosted SOL coins read Nov 5-8 (one every ~2.4 h) | n |
|---|---|
| **farmed**: the curve's whole history before the migration is under 20 transactions | **14 (64%; 95% ~43-81%)** |
| of them created, bought out and migrated in the same second | 12 (the other two: 16 s and 125 s old) |
| organic climbs (the bot's kind) | 8 |

With Nov 6's census (21 of 39, research/MEV_SNIPERS_NOV06.md) that is **35 of 61 (57%, 95% ~45-69%)**. So **~3,700-4,100
SOL of BOOST a day (57-64% of the ~6,400 SOL; US$0.33-0.37M) is spent buying back coins that nobody but the farmer and
the first-block snipers ever held.** The farmer's take is a few SOL a coin (REPORTED: a Jul 24 reverse-engineering,
[onchaindivers](https://onchaindivers.substack.com/p/the-176-sol-ghost-reverse-engineering), measured +2.7 and +4.15
SOL on two coins against a modelled +15; it comes from the snipers and buyers who follow the pumped pool, not from
pump.fun). pump.fun earns ~1 SOL of curve fees a farmed coin (0.95% of ~86 SOL) plus PumpSwap's protocol fee on the
pool's trades: farming is a small net positive for its revenue and a large share of its "US$106M re-injected"
figure. **The bot never trades a farmed coin** (they never sit at 85%; research/MEV_SNIPERS_NOV06.md), and each pool has
its own vault, so the farmers don't dilute our coins' buyback. Their 86 SOL a coin of curve buying is capital that an
anti-farm rule would push somewhere else, possibly into organic curves' last stretch: that is what crowding watch D is
for.

### 1b. The buyback's shape today (the same 22 coins)

| | median | range | Nov 5-6 (research/LAUNCHPADS_NOV06.md) |
|---|---|---|---|
| buys a coin | 29 | 27-30 (18 of 22; see the exceptions) | 29 (27-30) |
| gap between buys | 11.0 s = 52.9 slots | 52.2-53.4 slots on 20; 56.6 and 57.8 (a missed turn) | 11.3 s = 53 slots |
| spread of the gaps (p90 - p10) | 1.0 s | 1.0 on 20 of 22; 2.1 and 5.2 | - |
| first buy | 1 s | 0-12 s (one at 502 s) | 1 s |
| last buy | 322 s | 316-336 s on 18 of 22 | 328.5 s |
| **SOL still in the vault at 294 s (our sale window opens)** | **2.18 SOL in 3-4 buys** | 1.06-3.03 on normal coins | - |
| the last buy's size | 0.84 SOL | 0.32-1.68 | - |

- **The agent's buys are not a fixed 0.60 SOL.** 16 buys read on 3 coins: 0.32-0.84 SOL each, and the tokens bought
  vary with them (so not a fixed token amount either). It looks like a randomized size around ~0.6 SOL (mean 17.58 /
  29 = 0.61). Ideas #287's "0.60 SOL every 12 s" was the median. For the bot it changes nothing (the sale fires on
  the next buy, whatever its size), but it means pump.fun already randomizes one dimension of the agent.
- **~12% of the buyback (2.2 SOL) is still to come when our sale window opens**, in 3-4 buys 11 s apart; the sale
  fires on the first of them. Before Nov 4 it was 4-5 buys (~2.7-3 SOL). That number is now a monitored line
  (section 5).
- **Exceptions, 4 of 22:** one buyback started 502 s late and ended at 830 s (the "ragged" agent seen on Nov 4; a
  sale at 294-306 s would have found no buy and sold at the 306 s deadline). One vault held **9.24 SOL instead of
  17.58**, bought 15 times and was empty at 170 s, with 112 failed transactions around it (reason unknown; the monitor
  would read it as a low SOL and buys coin; 1 of 22, and 0 of 76 in the Oct 25-26 and Nov 5-6 calibrations). Two read
  as 17 buys ending at 181-192 s; one of them read again 30 minutes later showed 30 buys ending at 327 s, so at least
  that one was a lagging public-RPC node, not the agent.

## 2. What pump.fun has said, and how it treats its features (REPORTED unless marked)

**On BOOST:** the Jul 21 launch (default for every migration, "hardcoded into the migration sequence", creators can't
opt out, no end date; [KuCoin's explainer](https://www.kucoin.com/blog/pump-fun-boost-mode-explained), Jul 22) and the
Oct 14 "US$106M re-injected" post ([Odaily](https://www.odaily.news/en/post/5212040)). Nothing since. **Not one of the
20 posts in its developer channel (Nov 2025 - Oct 13, 2026) mentions BOOST, the buyback or farming (VERIFIED,
t.me/s/pump_tech_updates).** BOOST's amount, rhythm and buy size live in an off-chain agent, not in the on-chain
config (which holds only the switch and the signer): pump.fun can change them without a program upgrade and without a
post, as it did on Nov 4. An anti-farm rule, by contrast, would most likely need a change to `init_boost` or the
migration (an eligibility check), which is the kind of change the channel has always announced.

**How long pump.fun keeps a feature** (launch dates REPORTED from news; end dates REPORTED; the channel posts VERIFIED):

| Feature | Launched | Status | Lifetime |
|---|---|---|---|
| Mayhem mode (no BOOST on these coins) | Nov 12, 2025 (channel #29-30) | on; 31-44% of SOL graduations | 12 months+ |
| Creator rewards sharing | Jan 2026 (#33) | on | 10 months+ |
| Cashback coins | Feb 17, 2026 (#35) | **removed for new launches Sep 12-14, 2026** (Holder Rewards instead) | **7 months** |
| Tokenized Agents | Mar 13, 2026 (#38) | **discontinued Jun 30, 2026** ("needless PVP") | **3.5 months** |
| **BOOST** | Jul 21, 2026 (#43-44: the virtual reserves) | on; **retimed Nov 4** (11.9 -> 11.3 s, end 339 -> 327 s), unannounced | 3.6 months so far |
| Callout rewards | Aug 14, 2026 | on; referrers' share cut Nov 1 | 2.8 months |
| Holder rewards | Sep 12, 2026 | on | 2 months |
| 0.45% app fee with a 4x referral bonus | Oct 17, 2026 | the 4x bonus ended Nov 1-2 | 2 weeks (a promotion) |

Two removals in ~31 feature-months of trader-facing launch features: a hazard of ~6.5% a month (90% interval ~1-20%
a month on two events). At that rate BOOST survives another 6 months unchanged with probability ~0.7 (0.3-0.9), and a
year ~0.45. Both removals came with a stated reason ("needless PVP", "holders not traders") within weeks of community
complaints; neither was announced ahead. The same record says the next BOOST change is more likely a *tweak* (Nov
4's retiming, Callout's share cut) than an end.

## 3. The likely changes, ranked

Ranked by how likely each looks in the next ~6 months, from the record above and what each would cost pump.fun.

| # | Change | Why plausible | What it does to the bot's edge | First signal | Caught by |
|---|---|---|---|---|---|
| 1 | **Another retiming or shortening** of the agent (gap under ~10.8 s, or fewer buys) | done once already, off-chain, unannounced; the end is 16-30 s from our window's edge | one more step like Nov 4's puts the end at ~308 s: half our sales after the last buy (research/LAUNCHPADS_NOV06.md) | last buy under 312 s; the SOL left at 294 s under 1 SOL | the 312 s floor (Nov 6); **the new 294 s SOL floor**; the gap band |
| 2 | **An anti-farm rule**: no vault for a curve bought out in one block (or an age / holders / distinct-buyers condition at migration) | 57% of the buyback goes to farmers; pump.fun cut Tokenized Agents for "PVP"; Mayhem coins are already excluded, so the code path exists | none directly (our coins are organic). The farmers' ~26,000 SOL a day of curve buying goes elsewhere: watch for more late-stretch buyers and sellers on our coins (D) | a channel post (days ahead); a program redeploy; then the boosted share falls and **the unboosted coins read FARMED** | `boost_watch`/`program_watch` (hourly), **the channel reader**, the boosted-share alert **with the new farmed note**, D's farmed share |
| 3 | **A smaller BOOST** (a smaller share of the raise, or a cap) | the cheapest way to "reduce the bot subsidy" without ending the headline feature | large: each SOL of bid removed costs ~2 points a buy (research/BOOST_CROWDING_NOV06.md, F-based); a cut of ~1.5 SOL erases the planned +3%; a halving (-8.8 SOL) erases ~17 points | `spent_sol` outside ±5% on 12 of 20 (~1 h); possibly a config or program change first | the buyback monitor's SOL band (Oct 26) |
| 4 | **Randomized timing** (jitter on the 11 s gap) | the size is already randomized; Jupiter jitters its DCA by ±30 s for the same reason | small if the end stays past 306 s: the sale waits for the next buy, at most to 306 s | the gaps' spread over ~5 s on 12 of 20 | **the new gap-spread band** |
| 5 | **BOOST ends** (switch off, or vaults no longer funded) | the record's 6.5%/month hazard; a replacement feature | total: no buyer to sell into, the strategy is over | the switch (hourly read) or the boosted share at 0 **with the unboosted coins reading ORGANIC** | the switch pause (automatic); the boosted-share alert (35-45 min); the channel reader |
| 6 | A longer, slower buyback (more buys over 10-15 min) | plausible as an anti-sniping move | the bid per second at our sale halves; the window would need to move later | last buy over ~360 s (the band's high side); the SOL left at 294 s rises | the last-buy band (high side) |

Not ranked: BOOST extended to Mayhem or other coins (good for us: more coins, nothing to catch); a change in the burn
(what the agent does with the tokens doesn't change the bid).

## 4. What the bot does by itself today (VERIFIED in code)

| Protection | Reads | How fast | What it does |
|---|---|---|---|
| The on-chain switch (`engine.boost_watch_once`, `boost_enabled` in PumpSwap's global config) | hourly | ≤ 1 h | **pauses BOOST buys, paper too** (`_boost_can_buy`); an "error" message; held coins keep their exits |
| Config change (buyback bps, boost authority, fees) | hourly | ≤ 1 h | message only |
| Program redeploy (`program_watch_once`) | hourly | ≤ 1 h | message only; re-run the live rehearsal before real money |
| The buyback monitor (`strategy/buyback_watch.py`): SOL a coin ±5%, buys ±3, gap ±25%, first buy ±20 s, last buy ±6% and **the 312 s floor**, share boosted, signer, readable; **new: gaps' spread, SOL left at 294 s (band and a 1 SOL floor), farmed/organic note on unboosted coins** | 10 min after each graduation, ~12 others an hour plus the bot's own | 12 of 20 coins: ~1 h; 7 of 20 (boosted share): 35-45 min; 5 of 20 (floors): ~25 min | message only ("error"), one when it's back; `memebot doctor` FIX line |
| Crowding watch D (`strategy/crowd_watch.py`) | ~10 own coins a day | weekly medians | report and doctor lines; **no alert until ~Dec 8** |
| **New: pump.fun's developer channel** (`strategy/pump_channel_watch.py`) | every 6 h | ≤ 6 h after a post | "error" message when a post mentions the buyback or migrations, "status" otherwise; a doctor line |
| The sale itself (`boost_agent_from_s` 294, `boost_agent_deadline_s` 306) | every 2 s while held | - | sells on the agent's next buy from 294 s, **or at 306 s whatever happens**: a missing or early-ended buyback never leaves a coin unsold |
| The shadow book, the certification, the "below the plan" score | daily | days to weeks | the only things that see the *edge* change; nothing here reads a price |

What it does **not** do by itself: pause buys when the buyback stops for everyone but the switch stays on; move the
sale window when the buyback's end moves; stop when the buyback shrinks.

## 5. Built today (alerts only; no trading change; fingerprint 1eef0f8e unchanged)

1. **`memebot/strategy/buyback_watch.py` (PROBE_VERSION 2):**
   - `gap_spread_s`: each coin's p90 - p10 of the gaps between the agent's buys (1 s on 20 of 22 coins today, the
     block times being whole seconds). Alert when 12 of 20 coins sit over ~5 s: randomized timing that keeps the
     median gap, which the gap band couldn't see.
   - `left_at_sale_sol`: the SOL still in the vault just before the agent's first buy at or after 294 s (one more
     `getTransaction` per boosted coin, ~+9k Helius credits a month at 1 credit each; the monitor's own client).
     Today 2.2 SOL in 3-4 buys. Alert on the low side only (12 of 20 under ~1.1 SOL) and on a **fixed 1 SOL floor
     (5 of 20)**: a front-loaded or early-ending buyback where it bites us, the bid our sale lands into. A rise is
     good news and says nothing.
   - On an **unboosted** SOL coin (none today), one `getSignaturesForAddress` on its curve before the migration:
     `farmed` (under 20 transactions) or not. The boosted-share alert now ends with "all N unboosted coins read were
     FARMED: this looks like a rule against BOOST farming, which would leave the bot's coins boosted" or "the N
     unboosted coins read were ORGANIC climbs like the bot's: this looks like BOOST ending or shrinking for everyone
     (the on-chain switch is still on, so the bot keeps buying)". A failed curve read keeps the coin as unknown.
   - The module docstring, the request counts (5 a boosted coin, 2 an unboosted one, 1 a Mayhem or other-quote one)
     and tests/test_buyback_watch.py's fake chain (per-buy transactions, gaps, sizes, curve length) updated.
2. **`memebot/strategy/pump_channel_watch.py`** (new; `strategies.boost.pump_channel_watch`, on): fetches
   t.me/s/pump_tech_updates every 6 h (public HTML, no key, not behind pump.fun's Cloudflare wall; 4 requests a day,
   no RPC credits), parses the posts, remembers the newest number in the journal (`pump_channel`), and sends one
   message per batch of new posts with the number, date and first 400 characters: "error" when a post mentions the
   buyback, migrations, graduations, vaults or farming, "status" otherwise. The first read is silent. `memebot doctor`
   shows the newest post and when it was read (a NOTE if not read for 24 h). Wired in `cli.py` (next to the crowd
   watch), `engine.py` (`pump_channel_once`, a 6 h loop), `config.py` (one flag).
3. **`research/boost_future_probe.py`**: the reads above (`--days`, `--sample`, `--sizes <mints>`), public RPC at
   ≤ 0.3 requests a second; the raw JSON stayed in the session's scratch folder.
4. **tests/test_boost_future_nov08.py** (10 tests) and tests/test_buyback_watch.py (14, two request counts updated):
   all 24 pass; ruff clean on every touched file except memebot/engine.py's pre-existing import-order and long-line
   findings (none on the lines added here).

## 6. The contingency table

| The change | The bot, by itself | You (the owner) |
|---|---|---|
| **Switch off** (`boost_enabled` = 0) | pauses all BOOST buys within an hour, paper too; sells held coins on their normal exits; "error" message; doctor FIX | Nothing urgent: the pause is automatic. If it stays off a week, treat it as "BOOST ended" (below). |
| **Boosted share falls, the unboosted coins read FARMED** (anti-farm rule) | message within ~45 min saying so; keeps buying (our coins are still boosted); the shadow book keeps measuring | Nothing to change. Over the next 2 weeks read D's line in doctor (late buyers and dumpers a coin): if the farmers' capital moved to organic climbs, the crowd grows there. Expect pump.fun's channel post to have come first. |
| **Boosted share falls, the unboosted coins read ORGANIC** (BOOST ending without the switch) | message within ~45 min; **keeps buying** until the switch goes off | `/pause` (or `memebot set strategies.boost.enabled=false`) the same day: the 300 s sale has no buyer. Then as "BOOST ended". Section 7 proposes making this automatic. |
| **SOL a coin falls** (smaller BOOST) | "error" message within ~1 h with the old and new amount; keeps buying | Pause buys. Each SOL of bid lost is worth ~2 points a buy on F; a cut of 1.5 SOL or more erases the planned +3%. Resume only after a registered forward test at the new size (a new certification test either way: the edge was measured at 17.58). |
| **Last buy under 312 s on 5 of 20, or under 1 SOL left at 294 s on 5 of 20** (retiming / front-loading) | "error" message; keeps buying and selling at 294-306 s (the 306 s deadline still sells) | Decide whether to move the sale window earlier by the same shift (e.g. last buy 308 s: `exits.boost_agent_from_s` 264, `boost_agent_deadline_s` 276). It is a settings change: a new certification test, so batch it with the other pending changes (research/TEST_CALENDAR_OCT26.md). Until then the sale lands after the last buy on about half the coins. |
| **Gaps' spread over ~5 s on 12 of 20** (randomized timing) | "error" message; the sale still fires on the next buy, at most at 306 s | Nothing, unless the last-buy floor also trips. |
| **Last buy over ~360 s** (a longer, slower buyback) | "error" message (the band's high side) | Nothing immediate; the question "sell later?" goes to the shadow book's 240-360 s line (Ideas #210), not to a guess. |
| **A developer-channel post mentioning the buyback or migrations** | "error" message with the post's text within 6 h | Read the post. If it names a date, expect the on-chain alerts that day and check `memebot doctor` after. |
| **A program redeploy** | "error" message within 1 h | Before any real-money trade: re-run `python research/live_rehearsal.py` in both modes (research/LIVE_PATH_OCT26.md). Paper needs nothing. |
| **BOOST ended** (any of the above, lasting a week) | nothing more: the bot keeps scanning; with the switch off it buys nothing | Stop BOOST (`strategies.boost.enabled=false`). Park the stake (USDC lending ~5.6% a year or JitoSOL ~4.6%, ideas.md backlog). The project's next candidates are already registered or sketched: F3 forced sellers, F4 stablecoin mints, screen A1 (reads Jan 4), the parked #342 reversal. Keep the journal: the certification's record is the project's evidence. |

## 7. Proposals (owner's call, not built)

1. **An automatic pause when the buyback is gone but the switch is on:** pause BOOST buys when the monitor has read
   0 of the last 10 SOL graduations boosted (and resume when 8 of 10 are), exactly like the switch's pause. Today this
   can't trigger (100% boosted); it matters for real money, where a day of buying without a buyer costs ~60 stakes'
   worth of 300 s sales into nothing. A `strategies.boost.pause_when_unboosted` flag, default on, ~20 lines in
   `engine._boost_can_buy` reading `buyback_watch.evaluate`. It changes no trade while BOOST runs, so the fingerprint
   can stay unchanged if the flag is left out of it (your decision, since it is a trading rule).
2. **A pre-registered rule for moving the sale window** if the end keeps moving: window = (median last buy − 30 s,
   median last buy − 18 s) once the 312 s floor has tripped, with the shadow book's 240-360 s line as the check.
   Written down now, it is a plan; decided on the day, it is a guess.
3. **Re-run the probe monthly** (`python research/boost_future_probe.py --days 3 --sample 30 --out <dir>`, ~12
   minutes on the public RPC) and keep the farmed share and the boosted count a day next to this page: the two
   numbers that say whether pump.fun's incentive to act is growing.

## 8. Limits

- The 22-coin sample is one 3-day window (Nov 5-8); its farmed share's interval is wide (43-81%), and pooled with
  Nov 6's census it is 45-69%. The buys-per-day counts are exact; the coins-a-day figures divide by a sampled 29.
- The buy-size finding (randomized around ~0.6 SOL) rests on 16 buys of 3 coins; it changes nothing in the bot.
- The 9.24 SOL vault and the two 17-buy reads are unexplained; one of the three re-read as normal (an RPC lag). The
  monitor would count such coins against its bands; at 1-2 in 22 they can't trip a 12-of-20 rule.
- The feature-lifetime odds are a crude hazard rate from two removals; they say "a change within months is a real
  possibility", not more.
- Farmers' profits, pump.fun's revenue, the PUMP buyback and the SOL price are REPORTED (DefiLlama, news, one
  Substack analysis); the on-chain counts, amounts and timings are VERIFIED.
- Blinding: tokens and SOL amounts of single agent buys were read (mechanism); no price path, no buy-and-sell result,
  no rule outcome. Nothing to log.

## Sources

- On-chain (VERIFIED): research/boost_future_probe.py, public RPC, Nov 8 ~05:25-06:05 UTC; memebot/data/pumpswap_config.py
  for the switch (read Nov 6 in research/LAUNCHPADS_NOV06.md). Earlier: research/BOOST_MONITOR_OCT26.md,
  research/LAUNCHPADS_NOV06.md (the Nov 4 retiming), research/MEV_SNIPERS_NOV06.md (the farmed census),
  research/BOOST_CROWDING_NOV06.md (~2 points a buy per SOL of bid).
- pump.fun's developer channel (VERIFIED): [t.me/s/pump_tech_updates](https://t.me/s/pump_tech_updates), posts 28-47.
- Revenue and prices (REPORTED): DefiLlama [fees](https://api.llama.fi/summary/fees/pump.fun?dataType=dailyRevenue)
  and [prices](https://coins.llama.fi/prices/current/coingecko:solana,coingecko:pump-fun), Nov 8.
- BOOST's launch and farming (REPORTED): [KuCoin](https://www.kucoin.com/blog/pump-fun-boost-mode-explained) (Jul 22),
  [The Block](https://www.theblock.co/post/409815/pump-fun-token-graduation-rate-jumps-boost-changes-launch-incentives)
  (Jul 29: graduations ~8x June's), [onchaindivers](https://onchaindivers.substack.com/p/the-176-sol-ghost-reverse-engineering)
  (Jul 24), [Odaily](https://www.odaily.news/en/post/5212040) (Oct 14, US$106M).
- Feature history (REPORTED): Tokenized Agents launched Mar 13 ([The Defiant](https://thedefiant.io/news/defi/pumpfun-launches-automated-buyback-tool-for-ai-agent-tokens)),
  discontinued Jun 30 ([Crypto Briefing](https://cryptobriefing.com/pump-fun-kills-tokenized-agent-launch/)); Cashback
  Feb 17 ([Cointelegraph](https://regional-front.cointelegraph.com/news/pumpfun-launches-cashback-coins-rewards)),
  removed Sep 12-14 ([The Defiant](https://thedefiant.io/news/defi/pump-fun-drops-cashback-for-new-launches-adds-holder-rewards),
  [Crypto Briefing](https://cryptobriefing.com/pumpfun-holder-rewards-cashback-deprecated/)); Callout Rewards Aug 14
  ([Bittime](https://www.bittime.com/en/blog/pumpfun-fitur-callout-rewards)); the referral cut Nov 1-2 (research/LAUNCHPADS_NOV06.md).
