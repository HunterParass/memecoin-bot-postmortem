# Is the BOOST trade getting crowded? (Nov 6)

research/boost_crowding_study.py (its docstring has the method and the commands). Web sources in section 1; the
on-chain part was read from the public Solana RPC (read-only; shared with other studies on this machine, so it ran
at about one request a second). **VERIFIED** = measured here on-chain, or read from a primary source. **REPORTED** =
a third party or an earlier study, not re-checked. Blinding: mechanism only for coins that graduated on or after
Oct 17 (section 6).

## In plain English

- **The trade has been public from the first day.** pump.fun announced BOOST on Jul 21 with its size and window. On
  Jul 22 KuCoin described our exact play in print ("buy aggressively right at the end of the bonding curve phase",
  then sell "into the protocol's guaranteed buy wall"). By Jul 24 a write-up gave formulas for a related arb. By late
  July the graduation rate had doubled. Since then about a dozen open-source parsers decode the buyback, and several
  research repos name its wallet. I found no public bot or paid tool that sells this trade ready-made (REPORTED web;
  the code's existence VERIFIED by GitHub code search).
- **The crowd isn't new.** It formed in BOOST's first week, before F (Oct 2-16) was recorded. I read 36 boosted
  graduations on-chain, Jul 21 to Nov 6, plus one pre-BOOST control. On each one, a typical 20-50 wallets bought the
  last stretch of the curve (80-100% of the graduation price). A median of 8-14 of them sold half or more of their
  bag by 6 minutes after graduation. They sell early: half their sale SOL by about 90-105 s, after 7-9 of the
  agent's 29 buys, and 86-98% of it before our sale at 294 s. On an average coin they took about 10-17 SOL net out
  of the pool before our sale. By then the agent had put in about 15 SOL (VERIFIED). So most of the buyback already
  goes to this crowd, and it did on F's coins too. F's +4.6% a buy was measured with this crowd present.
- **No clear sign it's growing.** F's two weeks were actually the quietest of the BOOST period. After Oct 17 the
  numbers are back near late July and August's levels. Against all pre-Oct 17 boosted coins:
  - the wallets selling into the buyback rose from 11 to 14 a coin (median 8 to 14), the only change whose interval
    excludes zero;
  - the number of wallets buying the last stretch didn't change (32 to 34);
  - the share of their bag sold before our sale went from 0.53 to 0.60 (median unchanged, 0.58 to 0.57);
  - the SOL they took out before our sale went from 12 to 17 a coin (median 10 to 13).

  The other intervals are wide and include zero (VERIFIED, 12 coins after the cut, 24 before).
- **They don't front-run the agent.** Their pool buys just before an agent buy, and their sales just after one, come
  at about the rate chance gives (small counts). After Oct 17 there are slightly more sales right after an agent
  buy (18 against 12 expected): one to watch. Front-running the agent can't pay anyway: each agent buy moves the
  price about 1.2%, against a round trip of about 2.5% in fees (VERIFIED).
- **Why crowding would matter, and why this study can't settle it.** The pool's arithmetic is steep. Every extra SOL
  that others take out before our sale lowers our exit price about 2.5%, about 2 points a buy once never-graduates
  are counted (VERIFIED from the pool's own numbers before the cut). So crowding of just 1-1.5 SOL a coin would eat
  most of the +3% we plan on. Two things stop this study from seeing a change that small:
  - One coin's crowd varies by about 14 SOL, so seeing a 1 SOL change would take thousands of coins.
  - The SOL the crowd takes out mostly measures demand, not crowding. On pre-cut coins, more SOL out went with
    *higher* exit prices (correlation +0.42), because buyers after graduation absorbed it (-0.70 with everyone else's
    net flow). The one measure that went with *lower* exits was the share of the crowd's bag sold before our sale
    (-0.39), and its median hasn't moved.
- **Verdict: no evidence that crowding is eroding the edge.** The crowd was there when the edge was measured. The
  point estimates after Oct 17 lean slightly toward heavier dumping, but they sit within the noise and within the
  July-August range. Only the bot's own blinded tests can see a change of 1-2 points a buy. Keep planning on +3%; this
  gives no reason to lower it further, and no reason to raise it.
- **What we could do.**
  1. Add a mechanism-only "crowd at the exit" line to the buyback monitor, on the bot's own coins. It would track the
     share of the last-stretch buyers' tokens sold before 294 s, how many dump within 6 minutes, and how many sell
     right after an agent buy. It counts tokens, wallets and times, with no prices, so it can run during the blinded
     tests (Helius, ~30 requests a coin).
  2. Change nothing in the exit: the crowd is gone by ~2 minutes, and the agent keeps buying until ~327 s (~340 s
     before Nov 4).
  3. Don't try front-running the agent.

## 1. Is the trade public, and since when? (web)

- **Day 0, Jul 21:** pump.fun announced BOOST on X (status 2079580267354763392): "the new standard launch mechanism
  for EVERY new pump fun coin". The size (~17.6 SOL, ~$2,516 on USDC pairs) and the ~5-minute window were public
  from the start (REPORTED: KuCoin, The Block, the Substack below). The switch, the authority (HTVZ...) and the vault
  are in pump.fun's own IDL on GitHub (pump-fun/pump-public-docs, idl/pump_amm.json: `boost_buy_and_burn`,
  `boost_vault`; VERIFIED by GitHub code search). Since Oct 26 the bot reads them itself
  (research/BOOST_MONITOR_OCT26.md).
- **Day 1, Jul 22:** our exact play was described in print. KuCoin's explainer, quoted (REPORTED):
  - "Sophisticated actors may buy aggressively right at the end of the bonding curve phase", then sell "into the
    protocol's guaranteed buy wall during the BOOST phase"
  - "bots can easily strategize around this window"
  - the batches telegraph "to arbitrageurs exactly when protocol-guaranteed buying pressure will exist"
- **Day 3, Jul 24:** Onchain Divers, "The 17.6 SOL Ghost: Reverse-Engineering Pump.fun's BOOST Migration Arb"
  (Substack). It describes a *completion* arb: buy the rest of a stalled curve (~19 SOL at its sweet spot) and dump
  the bag into the boosted pool. Its claims (REPORTED):
  - "real, small, crowded"
  - two real trades made +2.7 and +4.15 SOL on 68-73 SOL
  - one sniper wallet appeared in 13 of 14 completions
  - ~230 stale curves were completed in the first 24 h

  This study's sample caught one such completion: a Jul 24 coin went from under 76% to graduation in 3 transactions,
  13.4 SOL from one wallet (VERIFIED).
- **Week 1, Jul 29:** The Block reported that the graduation rate rose from 2.5% the week before to 4.7%, and 6.7% on
  Jul 24 (~8x June's average). BOOST "directly incentivizes traders to bid bonding tokens harder" (REPORTED).
- **Since then:**
  - More explainers: Bitget CN, Jul 22; Blofin, "Why the Candle Right After Graduation Is Not Demand"; pumpfun.how.
  - On GitHub, a dozen parsers and SDKs decode `boost_buy_and_burn`: chainstacklabs/pumpfun-bonkfun-bot's IDL,
    0xfnzero/sol-parser-sdk, DefaultPerson/solana-dex-parser-go, nirholas/pump-fun-sdk, bitquery/solana-idl-lib.
  - Research repos that name the HTVZ authority:
    - filipmajercik1/graduatooor (Aug-Sep): "not capturable", it "fails on fees"
    - DemidovVladimir/delta_neutral_lp: an untested "sell into BOOST at +300 s" hypothesis
    - mowtiion/meme-quant-lab
    - GuiltedRose/Freya
    - achomadafaka/sniper-research (a BOOST fixture dated Oct 30)

  That the code exists is VERIFIED (GitHub code search, Nov 6). What these repos trade can't be seen from outside.
- **No public tool sells the trade.** I searched the web, GitHub code and repos on Nov 6. No open-source bot or paid
  Telegram tool automates "buy late on the curve, sell into the buyback". Generic sniper bots and "sell after N
  seconds" bots do much the same by accident. research/ROUND3.md found the same on Oct 6 (REPORTED).

So the play was public from the first day, and its crowd formed in the first weeks. The useful questions are whether
that crowd is still growing, and whether it now sells more before our sale than it did on F's days (section 2).

## 2. On-chain: who buys the last stretch, and when do they sell? (VERIFIED)

**Method** (details in the script's docstring):

- **Coins.** pump.fun's main migration wallet was paged back to Jul 14 (84,000 transactions). Its transactions
  were drawn at random per period: a pre-BOOST week (Jul 14-20), Jul 21-24, then 7-day periods ending at Oct 17, and
  three periods after it. Only SOL-quoted, non-Mayhem, boosted migrations were kept.
  - Every sampled SOL migration from Jul 21 on was boosted. Mayhem coins were most of the pre-BOOST week's
    graduations (30 of 38).
- **The curve's last stretch.** Each coin's curve transactions were decoded backwards from the migration (pump IDL
  TradeEvent) until a trade left the price under 76% of the graduation price. A "late buyer" is a wallet with a buy
  whose average fill was 80-100% of the graduation price.
- **The agent's buys.** These come from the boost vault's history.
- **After graduation.** I followed each late buyer's token account from g to g+420 s. Sales and buys into the pool
  come from the pump_amm SellEvent/BuyEvent; a balance drop without a sale counts as "moved". Every flow is net of
  that wallet's own pool buys.
- **Caps** (to fit the RPC):
  - the 20-25 biggest bags were followed on each coin (every bag on the first coins): 408 smaller wallets on 17
    coins were counted but not followed, 5.7% of the late buyers' tokens
  - at most 5 decoded transactions a wallet
  - at most 250 curve transactions a coin (hit on 2 coins)
- **Sample.** I planned 8 coins a period. The shared RPC's limits and two container restarts cut it to 37 coins: 1
  pre-BOOST, 7 in Jul 21-Aug 28, 9 in Aug 29-Oct 1, 8 in F's weeks (Oct 3-16), 12 after the cut (Oct 17-Nov 6).
  Graduated coins only.

**Means a coin by era**. "Dumpers" are late buyers that sold or moved half or more of their bag by g+360 s. SOL out
is the late buyers' net take from the pool before our sale (g+294 s). "Tokens in before sale" is their net tokens
pushed into the pool before g+294 s, as a share of the pool's tokens at graduation.

| era | coins | late buyers | dumpers | SOL bought on the curve at 80-100% | bag at g, % of pool | share of bag out before 294 s | tokens in before sale | SOL out before 294 s |
|---|---|---|---|---|---|---|---|---|
| Jul 14-20 (no BOOST) | 1 | 47 | 9 | 31.6 | 52 | 0.36 | 14.9% | 3.2 |
| Jul 21 - Aug 28 | 7 | 20.3 | 14.3 | 20.8 | 36 | 0.77 | 24.6% | 15.2 |
| Aug 29 - Oct 1 | 9 | 25.8 | 9.2 | 18.4 | 37 | 0.49 | 8.2% | 10.9 |
| Oct 3-16 (F's weeks) | 8 | 49.0 | 10.4 | 24.6 | 52 | 0.36 | 10.9% | 10.4 |
| Oct 17 - Nov 6 | 12 | 33.8 | 14.3 | 27.0 | 44 | 0.60 | 20.1% | 16.7 |

**After the cut against every boosted coin before it** (24 coins). Means, with medians in brackets; the 90%
interval resamples coins on both sides:

| | before | after | after minus before |
|---|---|---|---|
| dumpers a coin | 11.1 (8) | 14.3 (14) | +3.3 [+0.2, +6.0] |
| late buyers a coin | 31.9 (25.5) | 33.8 (23.5) | +1.8 [-11.2, +14.5] |
| SOL bought on the curve at 80-100% | 21.2 (20.0) | 27.0 (21.1) | +5.8 [-1.4, +13.7] |
| share of the bag sold before our sale | 0.53 (0.58) | 0.60 (0.57) | +0.07 [-0.09, +0.23] |
| net tokens into the pool before our sale, % of the pool | 13.9 (14.1) | 20.1 (14.0) | +6.3 [-1.9, +15.8] |
| net SOL out before our sale | 12.0 (9.8) | 16.7 (13.0) | +4.7 [-4.2, +14.8] |

**When the dumpers sell** (share of their sales / of their sale SOL):

| era | 0-10 s | 10-60 s | 60-120 s | 120-240 s | 240-294 s | 294-306 s | 306-360 s | median sale (SOL-weighted) |
|---|---|---|---|---|---|---|---|---|
| Jul 21 - Aug 28 | 18/21% | 23/19% | 14/13% | 33/35% | 6/5% | 1/0% | 5/6% | 106 s |
| Aug 29 - Oct 1 | 16/25% | 19/21% | 21/12% | 34/27% | 1/1% | 1/0% | 8/14% | 98 s |
| Oct 3-16 (F) | 10/7% | 30/21% | 31/47% | 17/20% | 6/4% | 3/1% | 3/1% | 91 s |
| Oct 17 - Nov 6 | 19/16% | 21/21% | 17/21% | 26/25% | 9/14% | 1/0% | 7/3% | 105 s |

- **The pattern is the same in every BOOST era.** The dumpers sell early, mostly before ~4 minutes, and 86-98% of
  their sale SOL lands before our sale. They are not timing the end of the buyback. After Oct 17 a little more of
  their SOL (14% against 1-5%) was sold at 240-294 s, just before our sale. For our price that is the same as selling
  earlier, but watch it: sellers drifting toward 300 s would be the first sign of a race to our sale time.
- **They don't front-run the agent** (small counts, no consistent excess over chance).
  - Their pool buys 0-2 slots before an agent buy: 7 of 100 against 10 expected by chance (Jul-Aug), 9/75 (6),
    8/55 (4) in F's weeks, 5/104 (6) after the cut.
  - Their sales 0-2 slots after an agent buy: 16/177 (18), 12/148 (11), 8/120 (8), and after the cut 18/208 (12).
    The last week alone was 11/97 against 5 expected, a slight excess to watch.
  - The pool's own transactions per slot around each agent buy were 0.97-1.34x the window's average (6 pre-cut
    pools, signatures only; pools with a full 1,000-signature page were left out).
  - Front-running can't pay. Each agent buy is ~0.4-0.8 SOL into a pool of ~80-100 SOL, about a 1.2% price move,
    against a ~2.5% round trip in fees. graduatooor reached the same conclusion (REPORTED).
- **The pool is busy.** From g to the agent's last buy there were a median ~2,100 successful pool transactions a coin
  (526 to ~11,600, 1.5-32 a second; 8 pre-cut pools, signatures only).
- **Wallets are fresh.** 8 of the 432 dumper wallets showed up on two or more of the 37 sampled coins. One (omegoM...)
  was on 6 coins from Aug to Nov. A wallet count is not an operator count; the farms use fresh wallets too
  (research/ROUND3.md, REPORTED).
- **Before the cut only** (BLINDING; 24 coins): the dumpers paid 284 SOL on the curve at 80-100% and took 329 SOL net
  out of the pool by g+360 s, +16% before fees. This ignores their earlier buys and tokens moved elsewhere, and a few
  hot coins dominate it. research/ROUND3.md's narrower "copycats" lost 39% on Oct 5-6 (REPORTED).
- **The pre-BOOST week (one coin only):** 47 late buyers, 9 sold half by 6 minutes, 3.2 SOL out. That's anecdotal,
  but it fits the obvious: without a buyback there was little to sell into.
- **The whole flow** (q294, before the cut only, 24 coins): by our sale the agent had spent 15.0 SOL a coin. Everyone
  else took 22.1 SOL net: the late buyers 12.0, the rest (earlier holders, net of buyers after graduation) 10.1. The
  pool's SOL side fell from 85.0 at graduation to a mean of 77.8 at our sale. On the average coin the sellers absorb
  the whole buyback by then; the profit is in the coins where buyers after graduation absorb the sellers
  (research/TAILS_OCT26.md, REPORTED).

## 3. What crowding would do to our numbers

**The mechanism (VERIFIED arithmetic).** The pool is constant-product. If the SOL side is Q, the price is
proportional to Q squared.

- If others take 1 more SOL out before our sale, our exit price falls by a factor of about 2/Q. Our return falls by
  2Q / (85.0² × 0.88), the 0.88 being the entry's share of the graduation price.
- At the measured Q at our sale (77.8 a coin before the cut) that's **2.45 points a graduated buy for each extra
  SOL**: 2.2 at Q 70, 2.8 at Q 90, more on jackpots. Times the ~85% that graduate, **about 2.1 points a buy**.
- In tokens: each extra 1% of the pool's tokens pushed in before our sale lowers the exit ~2%, **about 1.7-2 points a
  buy**.

**The bound from the curve (VERIFIED arithmetic).** The curve's 80-100% stretch always sells 33.0M tokens for
12.1 SOL net, and 76-100% sells 41.2M tokens for 14.7 SOL, however many wallets play.

- More copycats can't make the late stretch's own bag bigger. They split it more ways, churn it, or add buys on the
  pool after graduation.
- The bags that matter more are the earlier holders'. The late buyers' bags at graduation are 35-50% of the pool's
  tokens, so most of what they hold came from buys before the stretch. The farm holds the rest.
- Crowding that hurts us would show as a bigger share of all bags sold before 294 s. Its most direct measure here
  is the share of the late bag sold before our sale. It moved from 0.53 to 0.60 (mean) and from 0.58 to 0.57
  (median).

**Scenarios** on the +3% a buy we plan on (F's +4.6%, with the jackpot-rate haircut, research/TAILS_OCT26.md):

| extra net take before our sale, not matched by extra demand | effect a buy | plan becomes |
|---|---|---|
| +0.5 SOL a coin (or +0.5% of the pool's tokens) | about -1 point | about +2% |
| +1 SOL (+1%) | about -2 points | about +1% |
| +1.5 SOL (+1.5%) | about -3 points | about 0 |
| +4.7 SOL (the measured mean change, taken at face value) | about -10 points | a loss |

**Why the last row isn't the reading.**

- **The take mostly measures demand.** On the 24 pre-cut coins, the late buyers' SOL out moved *with* the pool's
  SOL side at our sale (Pearson +0.42, Spearman +0.19). It moved *against* everyone else's net flow (-0.70). They
  sell more SOL on the coins that buyers after graduation pump. The dumper count (+0.38) and the late stretch's size
  (+0.30) also go with better exits: hot coins draw more of everything.
- **The one supply-side measure hasn't moved.** Only the share of the late bag sold before our sale went with worse
  exits (-0.39 / -0.42), and its median is unchanged.
- **The noise is far bigger than the effects that matter.** One coin's crowd varies by about 13.6 SOL (and 13.6
  points of pool tokens). Seeing a 1 SOL change at 90% confidence with 80% power would take about 2,300 coins on each
  side. At ~130 requests a coin that's out of reach on the public RPC, and too much for the bot's Helius budget.
- **The bot's own tests are the right instrument.** The blinded certification and the registered tests (~1,000
  buys) measure the result itself, crowd included.

**So:** no measurable crowding beyond what F was measured with. The post-cut point estimates lean slightly toward
heavier dumping (more dumpers, a bit more of the bag before our sale), but within the noise, and they are back at
late July and August's level, not above it. That's no reason to change the planned +3% a buy, the GO timing or the
sizing. If the crowding were real and unmatched by demand, 1-1.5 SOL a coin would be enough to cancel the edge, and
only the blinded tests would see it.

## 4. What we could do (testable)

1. **A crowd-at-the-exit line in the buyback monitor** (mechanism only, the bot's own coins first). For each coin the
   bot holds, after the probe's 10-minute wait, it would read the curve's last stretch, which the bot sees anyway.
   It would follow the top 10 late bags' token accounts to g+360 s (~30 Helius requests a coin, ~30k a month at ~30
   own coins a day) and record:
   - the share of the late bag sold before 294 s, the supply-side measure (median 0.57-0.58 before and after the
     cut)
   - dumpers a coin (median 8 before, 14 after)
   - the share of their sale SOL in 240-306 s (1-5% before, 14% after)
   - sales 0-2 slots after an agent buy against the chance rate

   It would show the weekly medians in the "is BOOST still the same" summary. It uses tokens, counts and times, no
   prices, so it can run during the blinded tests. An alert threshold should wait for ~4 weeks of baseline from the
   bot's own coins; the share-of-bag measure is the one to watch.
2. **The exit: no change.** The crowd is mostly gone by ~2 minutes, the agent keeps buying until ~327 s (~340 s
   before pump.fun sped it up on Nov 4, research/LAUNCHPADS_NOV06.md), and the farm
   dumps after the agent's last buy (research/ROUND3.md). Selling at 294-306 s stays right. A drift of the crowd's
   sales into 240-306 s, or more sales right after each agent buy, would be the signal to re-check the agent-timed
   sale's fill (the "sale on the agent's next buy" competes with those sellers in the same slots).
3. **Not worth doing.** Front-running the agent (fees), and following "smart" BOOST wallets (fresh wallets, 2% repeat).

## 5. Limits

- 37 coins, not the 136 planned: the shared public RPC was rate-limited (429s and a data-allowance 413) and the
  container restarted twice. The eras hold 7-12 coins, and one coin can move an era mean a lot.
- Graduated coins only. Crowding on the curve could also change how often 85% coins graduate; that's not measured
  here (the bot's graduation share is a registered test).
- The followed set is the 20 biggest late bags a coin (94% of the late tokens). Flows of tokens "moved" to another
  wallet count as tokens but not as SOL. Sales through other pools are missed; there's only one pool in the window.
- The pool slot counts are pre-cut and signatures only, and busy pools were left out (a full page).
- Only the late buyers' sales are measured after the cut. Everyone else's flow, including the farm's, would reveal
  the price, so it was read before the cut only (q294).

## 6. Blinding

- **Coins graduated on or after Oct 17 00:00 UTC (12).** Only wallet counts, timings, token amounts, SOL bought on the
  curve (at curve levels set by the rule's own definition of the stretch, not outcomes), and the late buyers'
  *aggregated* net SOL out of the pool were computed. The SOL out is printed as era means only, as the coordinator
  allowed. No price, return or pool reserve was computed. No dumper profit (SOL out over SOL in) was computed: the
  script prints it for coins before the cut only and refuses it after. The q294 step (the pool's SOL side at our
  sale) skips any coin at or after the cut in code. The per-coin log lines show counts only.
- **Caveat.** On pre-cut coins the late buyers' SOL out correlates +0.42 with the pool's SOL side at our sale. So the
  post-cut era mean of that flow is a weak, aggregated echo of outcomes, not a rule result. Logged as a precaution
  in research/EXPOSURE_LOG.md (Nov 7).
- **Debugging.** While checking the decoder I printed one coin's per-wallet moves: a coin graduated Aug 1 (pre-cut).
- No journal was opened, no `.env` was read, and nothing was committed.
