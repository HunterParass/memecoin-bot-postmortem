# r2-live: can the live bot compute each filter feature at its decision, and is it the same thing live?

Filter round 2 (Ideas #405), the protocol's bar items 3 and 4 (`research/quant/FILTER_ROUND2.md`). All numbers are
old history (Aug 10 - Oct 6, all 48 days research data) or F (`research/shadow_oct16.csv`, Sep 25 - Oct 16, already
read). Lifts follow the AMENDED BAR: kept buys' mean minus all buys' mean, points a buy, with a 90% interval from
resampling whole days. Nothing after Oct 16 was read (see the end).

## The short answer

**Live-ready (cheap).**
- **No sell in the last 5 s.** The CurveFeed already gets one curve state a slot, and a listener counting falling
  slots matches the trade-level rule on 96% of buys, with the same lift (+2.24 vs +2.21 on 48 days). That's 0 RPC
  credits and about half a day's build.
- On F's own buys it raises the graduation rate (+4.4 points on rule buys, 90% +1.5 to +6.8; +7.3 on look buys), but
  its return lift there is jackpot noise.

**Live-ready with one awaited read.**
- **Quiet/frenzy.** The bot already reads the latest 100 curve trades at every look (the crowd read's chain fallback,
  10 credits), but doesn't wait for it. Awaiting it gives quiet exactly, and frenzy on 96% of buys.
- The rule barely minds a stale read: lift +4.7 even 13 s late, which is the finalized read's lag.
- Cost: no extra credits (~18k a month if counted on its own), about a day's build.
- The trigger tape F records is **not** a stand-in for it. At ~60%, the same rule lifts +1.6 (n.s.) instead of
  +5.0, and agrees with the decision-time rule on 77% of buys.
- **r2-stack's QF|TQ** built this way (one page plus the listener) keeps its lift: +4.33 against +4.10, with 96% the
  same decisions.

**Live-ready if approximated.**
- **The farmer crowd.** The bot already reads the top holders at the look. A farmer registry needs the pool's
  sellers in each graduate's buyback window: ~100 credits a graduate, too many for the free plan. But the bot's own
  `farm_share` (free, at the look) agrees on F: +2.1 / +5.5 lift for skipping its top fifth.
- **The graduation model.** Its coin inputs come from the same read at the look, but two market inputs don't
  transfer:
  - the trigger count: the data counts every coin, the live scanner a fraction (3.9x fewer live). The frozen model
    barely uses it: 99% the same skips;
  - the rule's own recent results: live ones resolve late.

**Impractical on the free plan: smart / known wallets** (copy-trade, and r2-nevergrad's `x_*` family). They need
a wallet record over every coin that crossed 60%: ~2.6M credits a month by RPC backfill, so the $49 Helius plan. The
live analog the bot has (`crowd_known`, its own late-buyer store) points the other way on F.
- **r2-nevergrad's candidate A** lives on that record: `x_` alone lifts +5.00, without it ~+2.7. Verdict:
  impractical on the free plan, **live-ready on the $49 plan** (~3.5M of 10M credits, ~1 week's build); it agrees
  with F out of sample (n.s.).

**Direction on F (item 4).** On F's buys of Sep 25 - Oct 6 that the data also has (197 rule, 124 look):
- **Agree with F:** the farmer crowd, and no-sell-5s (by graduation only).
- **Disagree:** smart share clearly (clipped lift -14 / -21, intervals below 0); quiet/frenzy and known share point
  the wrong way.
- **Disagrees too: r2-stack's QF|TQ.** Clipped -7.5 / -11.1 (look buys -14.6 to -4.2).
- **Not the data's fault.** The data's own buys in those weeks show the same fade: every survivor's lift comes from
  Aug 10 - Sep 24. Around Sep 25 the signs turn.
  - The bot's own `farm_share` turns the other way, so it agrees with F.
  - Rebuilt on Aug 10 - Sep 24 it was the opposite: graduation -0.9 points for skipping its top fifth.
- **The live columns' own direction.** On F's own columns, high farm_share is bad (+2.1 / +5.5 lift for skipping
  it). A high buy share at the trigger is GOOD on F (skipping it: -3.9 / -5.3), the opposite of the old data
  (+2.7).


## 1. How the bot decides, and what it records when (the code, today's defaults)

The decision is the **look**. A coin becomes a trigger when the scanner first sees it at 60-97%, then:

1. the bot waits until it first sees the coin at 85% (`first`);
2. it looks again 15 s later (`buy_check_s`, config.py:359; engine.py:1924);
3. at that look it buys if the coin is at 85-97%; if not, it looks again every 60 s.

The filters' `decision_ts` is this look, or 2 s before the shadow book's priced entry if that comes first.

| Source | When it is read | What it holds | Code | At home today |
|---|---|---|---|---|
| The trigger's tape (`tape_*`) | **After the trigger, not at the look.** pump.fun's list 20 s after the trigger; from the chain, 120 s after, and only for coins the look already passed (decision class bought/account) | The 300 curve trades before the **trigger** (60%): counts, buyers, 1- and 5-min volume, the 5-min buy share, top holders | boost.py:1913-1946 (`tapes_once`, `_save_tape`), :1948-1997 (`_chain_tapes`); analysis/tape.py:23-70; TAPE_DELAY_S / CHAIN_TAPE_DELAY_S boost.py:183-186 | pump.fun refuses the PC since ~Oct 30, so only the chain path runs. **It never exists at the decision.** |
| The holders at the trigger | At the trigger (spawned) | Top 1 / top 10 wallets' share of the supply (getTokenLargestAccounts, programs left out) | engine.py:1405; boost.py:1762-1801 | runs (RPC) |
| The climb (`climb_*`) | At the first 85% sight + 1 s | The trades from 75% to 85% | engine.py:1966-1984; boost.py:1888-1911 | Awaited only if `min_climb_avg_buy_sol` > 0 (off: config.py:397). It reads pump.fun's list only, with no chain fallback, so **it fails at home**. |
| The crowd at the look (`farm_share`, `crowd_buyers`, `crowd_known`) | At the look, **spawned (the buy doesn't wait)** | The latest 100 trades before the look; buyers in its last 180 s; a farmer is a wallet the bot's own store saw as a late buyer of 3+ other coins | engine.py:2052; boost.py:1855-1886; store.py:624-638 | Chain fallback: getTransactionsForAddress, 10 credits, commitment **finalized** (chain_tape.py:108): ~13 s behind |
| The wallet clusters at the look (`buy_top10_pct`, `ent_*`) | At the look, spawned | Top 10 holders and their funders | engine.py:2055; boost.py:1803-1853 | runs (RPC) |
| The look's own reads | At the look, awaited | A fresh curve read (price, virtual SOL, complete, creator fee), the mint check, the market's pace (PumpPortal's launches and graduations in the last hour) | engine.py:2066-2090, :1955-1963 | runs |
| The CurveFeed | Every write, ~0.5 s after the trade (confirmed) | **One state a slot** for every curve at ~25-100%: price, virtual SOL, slot, writes, peak. It keeps only the latest state, but `listeners` see every write. | curve_feed.py:190, :219-258, :292-330; a listener already in use: strategy/late_curve.py:196 | runs (scan_source chain / fallback) |
| The graduation model (`grad_p`) | After the tape arrives | The bot's own model on the trigger's features | boost.py:1999-2017; analysis/grad_model.py | only for coins with a tape |

**The point:** nothing the bot records today is the last minute's trades **at the look**. The trigger tape is from
~60%, minutes earlier. The crowd read at the look is the right moment, but nothing waits for it, and its finalized
read misses the last ~13 s.

## 2. Parity: F's live values against the old history on the same coins (Sep 25 - Oct 6)

F's 1,285 triggers on the overlap's data days: 1,254 (98%) are in the old data. F's trigger comes a median 16 s after
the data's first 60% trade.

| F's column (live) | Rebuilt how | Coins | Agreement | Skip decisions agree |
|---|---|---|---|---|
| `tape_n_trades`, `tape_vol_1m_sol`, `tape_vol_5m_sol`, `tape_buy_count_share_5m`, `tape_net_5m_sol`, `tape_top10_share` (all 14) | memebot's own `curve_tape_features` on the data's trades before F's trigger second, the last 300 | 1,217 | r 0.993-1.000; n_trades exact on 100% of coins, volumes on 98-99% | **100%** at every cut tried (vol_1m >= 55, vol_5m >= 100.6, buy share > 0.7, 300 trades) |
| `holders_top10_pct` | Net curve trades a wallet, 1 s after the trigger | 1,111 | r 0.92 (Spearman 0.82); live a median 0.8 points lower (mean -2.8): transfers and program-owned accounts the trades don't show | 83% at 30%, 97% at 40% (the top decile: 97%) |
| `farm_share`, `crowd_buyers`, `crowd_known` | The bot's 180 s window and store, rebuilt on F's own coins; the look time from the data's emulated look | 206 | buyers r 0.82, known r 0.66, farm_share r 0.69 (0.71 on the 54 coins where the store is complete) | 84% at F's top fifth (61% of the live skips) |

In plain words: **the old data and the live bot read the same trades**, trade for trade. Where a feature differs, it's
when it is read or what store it counts against, not the data.

## 3. Direction on F (protocol item 4)

### 3a. F's own live columns, all of F (Sep 25 - Oct 16; `out/fcols.txt`)

Daytime buys only:
- the shadow book's rule buys: 1,063, at +6.33% a buy;
- the bot's look buys (bought, or refused only by the account): 622, at +13.98%.

Cuts are F's own quantiles, so these are directions, not rules.

| Skip | Lift, rule buys (90%) | Lift, look buys (90%) | The old data, same idea |
|---|---|---|---|
| farm_share top 20% (the bot's late-buyer farmers) | **+2.13 (+0.99 to +3.37)** | **+5.49 (+3.44 to +7.52)** | the same definition rebuilt: -0.70 before Sep 25, +0.82 after (clipped -0.92 / +0.63). filter-crowd's farmer: +1.00 on 48 days |
| grad_p bottom 10% (the bot's own graduation model) | **+2.49 (+0.65 to +4.52)** | **+2.53 (+0.07 to +5.70)** | (a different model) |
| tape_vol_5m_sol >= 100.6 (test V's cut; F was its discovery) | +8.14 (+2.46 to +13.17) | +8.47 (+2.27 to +13.88) | in-sample on F |
| tape_buy_count_share_5m top 30% (a lopsided 5 min at the trigger) | **-3.88 (-7.48 to -0.13)** | **-5.33 (-10.59 to -0.02)** | **+2.67 (+1.09 to +4.35)**: the opposite |
| tape_buy_count_share_5m bottom 30% | +4.54 (+0.71 to +7.82) | +7.93 (+4.49 to +10.63) | -1.37 (-2.83 to -0.04): the opposite |
| crowd_known share bottom 25% (few known late buyers) | **-3.96 (-6.58 to -1.84)** | **-5.45 (-9.26 to -2.24)** | the same definition rebuilt: +1.33 on 48 days; copy-trade's known_share_q25 says skip them too (+2.85): the opposite |
| holders_top10_pct top 10% | +1.87 (+0.03 to +3.73) | +1.65 (-0.99 to +4.88) | |
| climb_avg_buy bottom 10-30% (#198's small-buy climb) | -1.5 to -5.1 | -2.0 to -6.6 | why it was turned off on Oct 13 |

### 3b. The survivors at the decision, on F's buys (`out/on_f.txt`, `out/on_f_robust.txt`)

The buys are F's daytime buys of Sep 25 - Oct 6 that are also the data's eligible buys: 197 rule buys, 124 look buys.
- Both books bought them at the same second (median gap 0 s) and agree on graduation for 99-100% of them.
- The features come from r2-stack's table (each agent's own code, at the data's decision), at the frozen round-1 cuts.
- Returns are jackpot-heavy, so each skip is also scored clipped at +200%, and on the graduation rate (kept minus all,
  points), which no jackpot moves.

| Survivor | Lift on F, rule / look | Clipped +200%, rule / look (90%) | Graduation rate, rule / look (90%) | The data's own 872 overlap buys: lift / graduation | Verdict |
|---|---|---|---|---|---|
| quiet/frenzy | -10.4 / **-16.9 (-26.1 to -1.7)** | -4.1 / -6.2 (-12.2 to +2.5) | +1.3 / +1.7 | -0.09 / **-2.6 (-4.6 to -0.5)** | **disagrees** (wrong way, faded in the data too) |
| no sell in 5 s | -5.0 / -9.3 | +1.4 / +1.4 | **+4.4 (+1.5 to +6.8) / +7.3 (+4.1 to +9.3)** | -1.33 / +0.7 | **agrees on graduation**; returns noise |
| farmer crowd | +1.75 / **+3.84 (+0.54 to +6.59)** | +1.1 / +3.1 (+0.2 to +6.0) | +0.9 / +2.3 | **+1.18 (+0.44 to +1.97)** / +0.9 | **agrees** |
| known share q25 | -0.7 / -2.8 | -2.5 / -5.2 | -1.9 / -2.9 | -0.24 / **-1.4 (-2.4 to -0.5)** | wrong way, n.s. |
| smart share q50 | -8.2 / -13.8 | **-14.1 (-20.3 to -3.5) / -21.3 (-30.8 to -6.8)** | -6.7 / **-11.2 (-16.4 to -2.7)** | +1.02 / **-2.7 (-5.2 to -0.4)** | **disagrees** |
| graduation model skip10 | -8.3 / -11.4 | -1.2 / -0.7 | +1.2 / +2.1 | -0.92 / +0.3 | neutral |
| all six | -23.3 / -23.1 | | | | keeps 18-19%: no |

Rebuilt at F's own decision moment (here, not r2-stack's), quiet/frenzy and no-sell-5s give the same signs:
- quiet/frenzy: -9.1 on 293 rule buys, -17.4 on 142 look buys;
- no-sell-5s: -8.5 and -17.0.

**Where the survivors' lifts come from.** The data's own eligible buys, split in time (clipped lift / graduation
rate):

| Survivor | Aug 10 - Sep 24 (1,963 buys) | Sep 25 - Oct 6 (872 buys) |
|---|---|---|
| quiet/frenzy | +6.38 / +5.8 | -0.15 / -2.6 |
| no sell in 5 s | +3.22 / +3.3 | -0.17 / +0.7 |
| known share | +4.14 / +3.9 | -0.76 / -1.4 |
| smart share | +4.42 / +4.3 | -1.01 / -2.7 |
| graduation model | +4.21 / +4.4 | +0.48 / +0.3 |
| farmer crowd | +0.66 / -0.5 | +0.98 / +0.9 |
| the bot's own `farm_share`, top fifth (rebuilt, store of 1 look in 10; `out/farmstore.txt`) | -0.92 / -0.9 | +0.63 / +2.2 |
| the bot's own `crowd_known` share, bottom quarter (the same) | +2.34 / +2.5 | -0.64 / **-2.2 (-2.6 to -1.8)** |

At Sep 25 every survivor turns or fades to about zero, except the filter-crowd farmer (and no-sell-5s's graduation
effect, weaker). The bot's own two crowd measures turn the other way, which is why they agree with F (Sep 29 - Oct 16)
while the survivors don't.

By week, quiet/frenzy's lift was -15.9 in the week of Oct 5 and no-sell-5s's -5.0. The two strongest weeks were Sep
14 and Sep 21, round 1's holdout, where these were picked as survivors.

**So F and the old data agree with each other. What they say is that, by F's weeks, the tape and wallet survivors had
stopped working.** Only the farmer crowd, and no-sell-5s on graduation, carry into F.


## 4. The trigger isn't the decision (old history, 48 days, 2,835 eligible buys)

The trigger here is the emulated scanner's first look (seen_ts); the decision is qlab's decision_ts. Trades are
counted up to the decision less 1 s. `out/timing.txt`, `out/stale.txt`, `out/cost.txt`.

| Version of the feature | What it reads | Agrees with the survivor (skip decisions) | Lift on ret (90%) | Lift on ret_look |
|---|---|---|---|---|
| quiet/frenzy **at the decision** (the survivor) | trades in the last minute | - | **+5.03 (+2.67 to +7.49)** | +5.00 |
| quiet/frenzy **at the trigger** (what F's tape records) | the trigger's last minute | 77% | +1.56 (-0.82 to +4.07) | +2.00 |
| quiet/frenzy **from the CurveFeed** (one state a slot; cuts 30 / 0.70) | slots in the last minute, rising slots' share | 89% | +2.91 (+0.31 to +5.52) | +3.05 |
| the same, best of 24 cut pairs (an upper bound) | | 89% | +3.13 (+0.61 to +5.79) | |
| quiet/frenzy from **one 100-trade page** at the look | the newest 100 trades | quiet exact; frenzy 96% | ~same | |
| quiet/frenzy, the read **13 s stale** (a finalized read) | | 91% | +4.72 (+2.47 to +7.16) | +4.63 |
| no sell in 5 s **at the decision** (the survivor) | sells in the last 5 s | - | **+2.21 (+0.70 to +3.87)** | +2.09 |
| no sell in 5 s **from the CurveFeed** (no falling slot in 5 s) | | **96%** | **+2.24 (+0.63 to +3.99)** | +2.06 |
| no sell in 5 s **at the trigger** | | | +2.04 (+0.79 to +3.37) | +1.88 |
| no sell in 5 s, the read **3 s / 13 s stale** | | 89% / 79% | +1.14 / +1.49 | +1.79 / +1.65 |

- A minute at the decision has a median 87 trades (p90 321), and 46% of decisions have more than 100. Those are never
  "quiet", and their buy share over the newest 100 agrees with the whole minute's (r 0.97).
- The CurveFeed sees a median 60 slot-writes in that minute: ~1.5 trades a write.
- The 5-s sell signal needs a read under ~2 s old. The CurveFeed is ~0.5 s behind (FEASIBILITY B1); a finalized trade
  read is ~13 s behind.


## 5. Feature by feature

The budget, for every cost below:
- Helius's free plan is 1M credits a month, and the bot uses ~0.73M with L99, so ~0.27M is left.
- Live, the bot makes ~58 looks a day (F's median over 17 days) on ~200-280 triggers a day.
- The old data's 556 looks and 1,356 triggers a day are the whole market, not what the bot sees.
- Credits are Helius's: 10 per 100 full transactions (chain_tape.py:33), and 2 per 0.1 MB on a websocket
  (RPC_CUT_NOV08.md).

### 5.1 quiet/frenzy (filter-ml `rule_quiet_frenzy`: under 30 trades, or over 70% buys, in the last minute)

| | |
|---|---|
| Live source today | None at the decision. The trigger tape (`tape_vol_1m_sol`, `tape_buy_count_share_5m`) is the wrong moment and a different window. |
| Timing | Needs the 60 s before the look. The trigger is a median ~minutes earlier (60% vs 85%). |
| Parity with F | F doesn't hold it. The trades it would count match F's live reads exactly (section 2: the same trades, 100%). |
| Direction on F | **Wrong way on F's overlap buys**: lift -10.4 / -16.9, clipped -4.1 / -6.2, graduation +1.3 / +1.7 (n.s.). The data's own overlap buys: -0.09. |
| Smallest addition | Await the crowd read the look already starts (engine.py:2052): one getTransactionsForAddress page, and count the last minute. Quiet is exact (a full page means 100+ trades); frenzy agrees on 96%; it holds at 13 s stale (+4.72). Optional: commitment `confirmed` (supported; chain_tape.py:108 asks `finalized`). |
| Credits a month | **0 extra** (the call is already made at every look at home); ~18k if counted on its own. |
| Build | ~1 day: await with a timeout (as the climb read does, engine.py:1966-1980), the feature, a skip switch (off), tests. |
| Zero-call fallback | A CurveFeed listener (slots for trades): lift +2.9-3.1, 89% agreement. |

### 5.2 no sell in the last 5 s (filter-tape `tape_quiet_5s`; r2-stack's TQ, `since_sell_c` the same family)

| | |
|---|---|
| Live source today | None. |
| Timing | Needs the last 5 s before the look. A read more than ~2 s old loses half the lift (+1.1-1.5 at 3-13 s), so a finalized trade read (~13 s behind) is not good enough. |
| Parity with F | F doesn't hold it. The CurveFeed's slot states give it on 96% of buys, with the same lift. |
| Direction on F | Graduation **agrees** (+4.4 / +7.3 points, intervals above 0). Returns: clipped +1.4 / +1.4, the raw lift -5 / -9 (skipped jackpots). The data's own overlap buys: -1.33. |
| Smallest addition | A CurveFeed listener (`listeners`, curve_feed.py:190; one in use, late_curve.py:196). Keep each watched curve's last ~5 min of (arrival time, slot, virtual SOL); at the look, count the writes whose price fell in the last 5 s. If the feed dropped in that window, leave the feature missing (never skip on it). |
| Credits a month | **0** (the writes already arrive; scan_source chain/fallback). |
| Build | ~0.5 day. |

### 5.3 the farmer crowd (filter-crowd `crowd-farmer`; r2-stack's CF)

| | |
|---|---|
| Live source today | Not this one. The bot's `farm_share` (boost.py:1855-1886) is another definition: the SOL bought in the last 180 s by wallets its own store saw as late buyers of 3+ coins. It is read at the look but not awaited. |
| Timing | At the look: right. |
| Parity with F | F's `farm_share`, rebuilt from the data on F's own coins: r 0.69, 84% skip agreement at its top fifth. filter-crowd's own feature isn't in F. |
| Direction on F | **Agrees**. filter-crowd's: +1.75 / +3.84 lift, clipped +1.1 / +3.1, graduation +0.9 / +2.3. F's live `farm_share`, top fifth: **+2.13 (+0.99 to +3.37) / +5.49 (+3.44 to +7.52)**. The data's own overlap buys: +1.18. |
| Smallest addition: the holdings | Use the top 19 wallets instead of every holder. That's getTokenLargestAccounts' 20 accounts less the curve's, a read entities_at_buy already makes at the look (engine.py:2055). On the 2,418 buys from Aug 17 (`out/farmer.txt`): r 0.98 with the all-holder share; 98% of the all-holder skips are caught; lift +0.77 (the full one +1.05). |
| Smallest addition: the registry | Every graduate's pool sellers from g to g+330 s, the agent left out. That's a median 412 swaps (mean 996) a graduate, ~100 credits. Seeing 1 graduate in 3: r 0.90 with the full registry, lift +0.98. |
| Credits a month | The whole market's ~800 graduates a day: ~2.4M. One in 3: ~0.8M. The bot's own ~150-200 graduates a day: ~0.5M. **None fits the free plan.** |
| The free alternative | **The bot's own `farm_share`**, which it already computes at every look from the crowd read. It is the strongest feature on F here (+2.1 / +5.5). But rebuilt on the old data (`out/farmstore.txt`, with a store of 1 look in 10, near the live ~58 a day), its top fifth was worth skipping only from Sep 25: clipped +0.63, graduation +2.2 points (+1.1 to +3.4). On Aug 10 - Sep 24 skipping it cost: graduation -0.9 (-1.7 to -0.1). That's the survivors' flip, the other way round. |
| Build | `farm_share` as a filter: ~0.5 day (await the crowd read; one switch). filter-crowd's own version: ~3 days plus a paid plan. |

### 5.4 smart / known wallets' share (copy-trade `smart_share_q50` / `known_share_q25`; r2-stack's SS, KS)

| | |
|---|---|
| Live source today | None. The nearest is the bot's late-buyer store (`crowd_known`: late buyers seen on 2+ other coins). |
| Timing | At the look: every buyer of the coin since its first trade, each judged by a record over every trigger coin's settled result. |
| Parity with F | F doesn't hold it. Its live analog, `crowd_known`, rebuilt on F's coins: r 0.66. |
| Direction on F | **Smart share disagrees**: clipped -14.1 / -21.3 (intervals below 0), graduation -6.7 / -11.2. Known share: wrong way, n.s. F's own `crowd_known` share, bottom quarter: **-3.96 / -5.45** (skipping coins with few known late buyers hurts). |
| Smallest addition | (a) The coin's whole tape at the look: ~120 credits median (1,152 trades). (b) A wallet record: every trigger coin's tape to 1 h after the trigger, plus its pool trades to g+900 s. |
| Credits a month | (a) ~0.21-0.24M. (b) ~1.4M on the bot's own ~280 triggers a day; ~5M+ on the whole market the record was built on. **Impractical on the free plan**: needs a paid plan, and even then it would count a different universe of coins. |
| Build | ~3-5 days (a wallet-record store, settlement times, the reads). |

### 5.5 the graduation model's inputs (filter-ml `ml_grad_skip10`; r2-stack's ML)

The 21 inputs are trig_1h, grad_1h, grad_6h, rule_mean_6h, rule_last10, held_6h, hour, weekday, flow_1h,
age_trig_min, age85_min, climb_s, n_1m, bshare_1m, bshare_5m, vol_5m, under_high, net_1m, need_sol, eta_1m and
eta_5m.

| Input group | Live source | Fits? |
|---|---|---|
| n_1m, bshare_1m, bshare_5m, vol_5m (the coin's last 1-5 min) | The awaited read at the look (5.1), 1-3 pages | yes, 10-30 credits a look (~18-55k a month) |
| net_1m, need_sol, eta_1m, eta_5m, under_high (price and net flow) | The CurveFeed (virtual SOL a slot: the net flow exactly; the peak) | yes, 0 credits, with the listener of 5.2 |
| age_trig_min, age85_min, climb_s | The feed's first-sight times (curve_feed.py:246-248), the launch's creation time | yes, but the live trigger is the scanner's first sight, a median 9-16 s after the data's first 60% trade |
| hour, weekday | the clock | yes |
| grad_1h, grad_6h | PumpPortal's migration count (the look's `pace_live`, engine.py:1957) | yes: every graduate crossed 60%, so the counts mean the same |
| trig_1h | the bot's own triggers | **no** in level: the data counts every coin's first 60% trade, a median 70 an hour against the 18 F's scanner saw (3.9x). But the frozen model barely uses it: rescored with F's count, its scores agree to r 0.999 and 99% of its skips are the same (`out/gradinputs.txt`) |
| rule_mean_6h, rule_last10, held_6h | the bot's own shadow book | **late**: live results are scored from candles (GeckoTerminal, then the chain rescue after ~7 h), so the last 6 h is partly unscored at the look |
| flow_1h (SOL through curves at 85%+, last hour) | the CurveFeed | approximate: the feed gives each slot's net change, not the gross SOL |

Direction on F: neutral. Lift -8.3 / -11.4 (skipped jackpots), clipped -1.2 / -0.7, graduation +1.2 / +2.1 (n.s.).

The bot's **own** live graduation model is a different thing: `grad_p`, trigger features, refitted weekly
(analysis/grad_model.py).
- Skipping its bottom 10% lifted F by **+2.49 (+0.65 to +4.52) / +2.53 (+0.07 to +5.70)**.
- But it is scored only once the tape arrives, and at home that's 120 s after the trigger and only for coins the look
  passed (boost.py:1955-1958). So it doesn't exist at the decision either.
- To have it at the look: fetch the 3-page trigger tape at the look instead of after it. That's ~30 credits a look,
  ~53k a month, and its reads come before the buy.


## 6. r2-stack and r2-nevergrad

**r2-stack** (`candidate.json`: QF|TQ, skip if n_1m < 12, or bshare_1m > 0.75, or no sell in 5 s;
`out/candidates.txt`).

| Build of the candidate | Lift on ret (90%), 48 days | Agrees with the candidate |
|---|---|---|
| the trades (as built) | +4.10 (+1.94 to +6.54) | - |
| **live: one 100-trade page at the look (QF) + a CurveFeed listener (TQ)** | **+4.33 (+2.15 to +6.74)** | **96%** |
| the CurveFeed alone | +3.21 (+0.58 to +5.83) | 93% |
| today's finalized read only (13 s stale) | +3.07 (+0.69 to +5.62) | 83% |

- **Live-ready and cheap.** No extra credits: the page is the crowd read the look already makes.
- Its note says "~556 looks a day -> ~0.17M credits a month". That's the data's whole-market look count. Live it's
  ~58 a day, ~18k credits even if counted on its own.
- **On F it disagrees.** F's overlap buys (197 rule / 124 look): lift -14.0 / -21.8; clipped -7.5 / **-11.1 (-14.6
  to -4.2)**; graduation +0.8 / +1.6. It inherits quiet/frenzy's fade.

**r2-nevergrad's candidate A** (`candidate.json`: the sudden-death score, a ridge logistic over 51 `w_*`, 35 `x_*`
and `w_stale`; skip the top 30%). It clears the walk-forward bar (lift +4.83, 7/8 folds). `out/a_live.txt`.

**(c) Where its lift lives.** A's own walk-forward procedure (r2-nevergrad's code, unchanged), re-run per fold with
fewer features:

| Feature set | Live source | Lift on ret (90%), 8 folds | Folds up | F's buys, out of sample (folds Sep 28, Oct 5): clipped lift, rule / look |
|---|---|---|---|---|
| A as built (`w_` + `x_`, 87) | the registry + the coin's whole tape | +4.83 (+2.76 to +7.20) | 7/8 | +3.48 / +3.90 (n.s.); graduation +3.4 / +3.5 |
| A without `w_stale` (86) | the same | +4.74 (+2.69 to +7.10) | 7/8 | |
| **`x_` only (35)** | the registry + the coin's buyers at the look | **+5.00 (+2.82 to +7.58)** | 7/8 | +4.33 / +3.06 (n.s.); graduation +3.6 / +3.0 |
| `w_` only (51) | the coin's whole tape at the look | +2.72 (+0.70 to +4.95) | 6/8 | **-4.43 / -4.62**; graduation -2.0 / **-4.2 (-7.8 to -0.5)** |
| `t_` only (62: one page + the CurveFeed) | free | +2.72 (+0.72 to +4.90) | 6/8 | |
| `t_` + 3 last-120-s `w_` + 3 top-holder shares (68, all free-plan) | one page, the feed, getTokenLargestAccounts | +2.71 (+0.86 to +4.80) | 5/8 | +0.54 / +2.83 (n.s.) |
| 3 last-120-s `w_` + 3 top-holder shares (6) | 1-3 pages + one holders read | -0.47 | 4/8 | |

- **A's lift is the registry.** `x_` alone is as good as A (+5.00), and it is the part that agrees with F out of
  sample (n.s., 124-197 buys on 6-8 days).
- Dropping `x_` halves the lift to ~+2.7, the level of the free tape features, and the `w_` half alone goes the wrong
  way on F.
- Almost every `w_` feature needs the coin's whole tape: holders, creator, snipers, cost basis. The `x_` features need
  the coin's buyers since its first trade too. So the cheapest A that keeps its lift is "`x_` only", and it still
  needs both: the registry, and one whole-tape read at each look.

**(a) Getting every trade with its wallet, on the home PC.**

| Way | What it costs | Verdict |
|---|---|---|
| Helius `logsSubscribe` on the pump.fun program (each trade's TradeEvent carries the wallet) | Measured Oct 26 (ONCHAIN_DISCOVERY_OCT26.md): 213 notifications/s, ~18M a day, 68% of them failed transactions, 382 KB/s, ~33 GB a day. At 2 credits per 0.1 MB that is **~20M credits a month** | over the free 1M and Developer's 10M; Business ($499) only |
| The same on the **public RPC** | free, but ~1 TB a month down, and the public node dropped ~22 times in 20 min (FEASIBILITY). Every drop is a gap the registry must backfill | free but fragile |
| Helius `programSubscribe` (the curve feed, any width) | ~155k a month for today's zone, but **no wallets**: account states only | can't build `w_`/`x_` |
| Helius `transactionSubscribe` (enhanced websocket) | not on the free plan (Developer and up, per helius.dev/pricing); billing not stated | untested |
| PumpPortal `subscribeTokenTrade` (the bot's client parses `traderPublicKey`: pumpportal.py:131) | metered: 0.01 SOL per 10,000 events, with an API key and 0.02 SOL (pumpportal.fun/data-api). There is no all-trades stream: you subscribe coin by coin. From each coin's first CurveFeed sight (25%): at least ~0.73M events a day (more counting the coins that never reach 60%), **~0.7 SOL a day, ~22 SOL a month or more**. From creation, every coin: several times that | impractical (real SOL) |
| **RPC backfill**: one `getTransactionsForAddress` pull of each coin's curve, from its first trade to 1 h after it crossed 60%. The CurveFeed already sees every crossing; PumpPortal's free launch events give the mints | ~797k trades a day on ~1,330 coins (8 sample days) at 10 credits per 100: **~2.6M credits a month** | **fits Helius Developer ($49, 10M)**; not the free plan |
| The coin's own tape at each look (for `x_` and `w_`) | a median ~470 trades (all looks) to ~1,150 (eligible buys), 50-120 credits a look, ~58 looks a day: **~0.1-0.2M a month** | fits the free plan's ~0.27M headroom on its own |

- A stream started at the CurveFeed's first sight (25%) misses only 9% of the trades the registry counts; a backfill
  at the look fills them.
- **(b) Memory and disk.** The 7-day registry is ~250k (wallet, coin) rows a day, ~1.75M for 7 days, 11 columns: ~100
  MB in memory, ~250 MB in SQLite with an index on the wallet. Raw trades need keeping only until a coin closes (1 h
  after its trigger, or its graduation): a few hundred coins at once, a few MB. The home PC carries this easily.

**Verdict on A:**
- **Impractical on the free plan.** The registry alone is ~2.6M credits a month.
- **Live-ready on the $49 Helius Developer plan.** About 2.6M (registry) + ~0.2M (looks) on top of today's ~0.73M:
  ~3.5M of 10M.
- Build: ~1 week (a backfill scheduler on the feed's 60% crossings, the registry store with each coin's outcome time,
  the 35-87 features at the look with an awaited whole-tape read, and a parity check against qlab on a recorded day).
- Or try it free on the public RPC's whole-program stream, accepting ~1 TB a month and gap repair.
- **Risks.**
  - The registry must be continuous: the old data's has gaps, and r2-nevergrad notes the record's make-up shifting
    from Sep 26.
  - `w_stale` must go: it is a data artifact.
  - A paper test should record A's features for a while before it reads anything.

**So the score that agrees with F is the one the bot can't compute on the free plan.**

## 7. Plain-English conclusions

1. **The data is right.** The old history's trades and the live bot's own reads agree trade for trade (F's trigger
   tape: 100%).
   - So any feature built from a coin's trades can be measured live the same way, **if it is read at the same
     moment**.
   - Holders and the bot's crowd store agree less (r 0.7-0.9), because of what they count, not the trades.
2. **The moment is wrong today.**
   - Every survivor is measured at the 85% look, and nothing the bot records is.
   - Its trigger tape is from ~60%, minutes earlier. Quiet/frenzy built on it keeps a third of the lift, so F's
     tape columns are not these features.
   - The crowd read at the look is the right moment, but the buy doesn't wait for it, and its finalized read is
     ~13 s behind.
3. **Making the tape survivors live is nearly free.**
   - Await the one 100-trade read the look already makes, and add a CurveFeed listener for the seconds-scale sells.
   - r2-stack's QF|TQ built this way keeps all of its lift on the old data (+4.33 vs +4.10, 96% the same decisions).
   - Cost: 0 extra credits and ~1-1.5 days of build, all of it recording-only until a test turns a skip on.
4. **The wallet-record features can't run on the free plan.** That's copy-trade's smart/known shares, r2-nevergrad's
   `x_*`, and filter-crowd's farmer registry.
   - They need the trades of every coin that crossed 60%: ~2.6M credits a month by RPC backfill, ~20M by a
     whole-program stream.
   - r2-nevergrad's candidate A is exactly this: its lift is the registry. On the $49 Helius plan it fits (~3.5M of
     10M), with ~1 week of build.
   - r2-nevergrad's `w_*` (the coin's whole tape at the look) is ~0.2M a month: possible only by giving up most of
     the headroom, or on a paid plan.
5. **But on F's weeks most survivors stop working, and it isn't a measurement problem.** On F's own buys, and on the
   old data's own buys of the same days (Sep 25 - Oct 6):
   - **reversed:** quiet/frenzy, smart share and known share;
   - **noise:** the graduation model;
   - **held:** only the farmer crowd, and no-sell-5s on graduation.
   - F and the data agree coin by coin (graduation 99-100% the same), so this is the market moving, not the bot
     measuring differently.
   - All the survivors' lifts come from Aug 10 - Sep 24, with the two strongest weeks on round 1's holdout, where
     they were picked as survivors.
6. **The bot's own `farm_share` is the one live, free feature that agrees with F**: skipping its top fifth lifts +2.1
   on rule buys and +5.5 on look buys, intervals above zero.
   - But rebuilt on the old data it was worth skipping only from Sep 25. Before that, skipping it cost (graduation
     -0.9 points).
   - **The market turned around Sep 25, and most features' signs turned with it.**
   - The exceptions are filter-crowd's farmer (small, the same sign in both periods) and no-sell-5s's graduation
     effect.
7. **For the forward paper test.**
   - Whatever candidate goes forward, record its features at every look first: the awaited read, the listener,
     `farm_share`, `grad_p`. That costs nothing beyond today's calls.
   - Start the test only once they show up in the journal at the decision's own time.
   - The registered test then reads features that are known to exist live, at the moment they're used.
   - Expect QF/TQ-style rules to be weaker than the 48-day walk-forward says: on F's weeks they were already
     reversed.


## Files, variants, blinding

- Each script writes `out/<name>.txt`. In them, "live minus rebuilt" always means the second-named version (the
  one the bot has or could have) minus the first.
  - `live_parity.py`: `parity`, `fcols`, `timing`, `cost`, `farmer`, `gradinputs`.
  - `on_f.py`: the survivors on F's buys. `on_f_robust.py`: the same, clipped and on graduation.
  - `candidates.py`: r2-stack's and r2-nevergrad's candidates, live builds and F.
  - `farmstore.py`: the bot's own farm_share on the old history. `stale.py`: a stale read against the lift.
  - `a_live.py`: r2-nevergrad's candidate A re-run with fewer features (its own code, imported read-only with no
    bytecode written), the registry's size, and the trades a day it is built from.
- The other agents' files were read, never written: r2-stack's `cache/table.parquet` and `candidate.json`, and
  r2-nevergrad's `candidate.json` and `cache/feats_all.parquet`. r2-stack withdrew its candidate.json at ~17:00 UTC;
  `candidates.py` keeps the rule as it was read at ~16:55.
- Caches (feature tables) go to `$R2LIVE_CACHE` (the scratchpad), not the repo.
- **Variants.** This lane chooses no filter, so nothing here is a candidate.
  - Every F-column lift in `out/fcols.txt` was cut at F's own quantiles (3 cuts x 11 columns x 2 sets of buys, plus
    5 fixed cuts). They show direction, not a rule.
  - The feed version of quiet/frenzy was tuned over 24 cut pairs on all 48 days (section 4): an upper bound of what the
    feed keeps.
  - A's feature subsets: 7 sets plus 2 on F (`x_` only, `t_` + `x_`: +4.13). They measure what a cheaper build keeps;
    none is a new candidate.
- **Blinding.**
  - F is Sep 25 - Oct 16; the old data ends Oct 6. No BOOST outcome after Oct 17 was opened.
  - Read only for mechanism (no results): the bot's code and the other agents' code. Helius's public documentation
    page for getTransactionsForAddress (commitments).
  - Nothing to log in research/EXPOSURE_LOG.md. No secret or `.env` was read.
