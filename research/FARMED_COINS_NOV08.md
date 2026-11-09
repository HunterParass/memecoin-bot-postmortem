# Farmed BOOST coins: who they are, what they take, and whether we can ride them (Nov 8-9, 2026)

## In plain English

1. **About half of all boosted coins are farmed, and it is not growing.** 51 of 100 boosted SOL coins checked on 9
   days (Oct 14 - Nov 7) were farmed: 41% on Oct 14-16, 56% after (95% interval 44-67%). Farmed coins a day: ~270 in
   mid-October, ~220 on Nov 6-7. Flat to down (VERIFIED, on-chain).
2. **pump.fun pays farms about 4,000-5,500 SOL a day of buyback** (range 2,400-6,600): roughly half of all its BOOST
   money on SOL coins.
3. **A farm's cycle:** one block: create the coin, buy the whole curve (86.07 SOL, every time), migrate, and usually
   buy 58-168 SOL more of the new pool. Then it sells into the agent's buys or right after the last one. Every pool
   read ends with under 2 SOL in it. One farm read end to end made +5.5 SOL on 144 SOL in 5 minutes.
4. **There are several farms, not one.** 10 coins read in full came from at least 7 separate wallet sets.
5. **A trade for us? Not one I would build now.** On 4 farmed coins of Oct 16, buying just after the farm's pool
   buy and selling at 300 s gained +14% to +29% before costs (all 4 up). But that is 4 coins, one day, one farm
   style that held through the buyback. On Nov 7, 4 of 5 farms sold during the buyback, and a farm holds ~99% of
   the coin: when it sells first, the buyer loses nearly everything.
6. **What to do:** nothing in the bot. If you want to know, say yes to the paper-only forward test in section 5
   (it reads the chain, trades nothing). Keep the farmed-share line in the crowd watch: it is the early warning
   that pump.fun is about to close this.

**How to read this.** VERIFIED = read from the chain here (public RPC, read-only, research/farm_probe.py). Points =
% of the stake. Blinding: after Oct 17 only counts, amounts and timings were read and printed. Prices and returns
were computed only for coins created before 2026-10-17 00:00 UTC (the code refuses later coins; tested). Farmed
coins are never the BOOST rule's coins (the scanner never triggers on them). No exposure to log.

## 1. How it was measured

- **The agent's history:** every signature of the buyback agent from Oct 13 23:57 to Nov 8 05:20 UTC: 483,487
  successful buys (511 pages). Boosted pools a day = buys / 29.
- **The census:** on 9 days, 8-14 agent buys spread evenly over the day. For each: the pool and coin, then the
  coin's curve signatures *before* that buy (so bots hitting the dead curve later don't count). Farmed = fewer
  than 60 curve signatures. The split is clean: 40 coins had under 20, 11 had 20-59, 1 had 60-199, 48 had 200+.
  16 of 116 sampled buys were on non-SOL pools (14%) and are left out.
- **The cycles:** 10 farmed coins read in full (5 of Nov 7, 5 of Oct 16): every curve transaction, the migration,
  the pool's first transactions, each farm wallet's own trades (through its token account), who funded it, and
  what the pool holds now.

## 2. How much is farmed, and how much BOOST money goes there (VERIFIED)

| Day (UTC) | Agent buys | Boosted pools (buys / 29) | SOL coins checked | Farmed | Share |
|---|---|---|---|---|---|
| Oct 14 | 23,212 | 800 | 11 | 4 | 36% |
| Oct 15 | 20,932 | 722 | 11 | 5 | 45% |
| Oct 16 | 21,629 | 746 | 12 | 5 | 42% |
| Oct 20 | 21,094 | 727 | 9 | 3 | 33% |
| Oct 25 | 17,149 | 591 | 12 | 10 | 83% |
| Oct 30 | 17,137 | 591 | 8 | 5 | 62% |
| Nov 3 | 22,393 | 772 | 11 | 6 | 55% |
| Nov 6 | 14,604 | 504 | 14 | 6 | 43% |
| Nov 7 | 14,641 | 505 | 12 | 7 | 58% |

| Period | Farmed share (95% interval) | SOL pools a day (86% of all) | Farmed coins a day | BOOST SOL to farms a day (x 17.58) |
|---|---|---|---|---|
| Oct 14-16 | 14 of 34 = 41% (26-58%) | ~650 | ~270 | **~4,700 (3,000-6,600)** |
| Oct 17 - Nov 7 (5 sampled days) | 37 of 66 = 56% (44-67%) | ~560 | ~310 | **~5,500 (4,300-6,600)** |
| Nov 6-7 only | 13 of 26 = 50% (32-68%) | ~435 | ~220 | **~3,800 (2,400-5,200)** |

- **Growth: none visible.** The share moves between 33% and 83% from day to day (small samples), with no trend the
  intervals can separate. The number of boosted pools fell from ~750 a day to ~500, so farmed coins a day are flat
  or lower.
- pump.fun's whole buyback on SOL coins is ~7,600-11,400 SOL a day. Farms take about half.
- It agrees with the earlier checks: 21 of 39 (Nov 6 evening) and 6 of 8 (Nov 7).

## 3. The farm's cycle (10 coins; mechanism only)

**The opening is identical everywhere.** All in one block, back to back:

1. Create the coin. The creator buys 0.01-0.1 SOL.
2. 1-3 transactions buy the rest of the curve for 2-7 wallets. **Total curve SOL in: 86.068 on all 10.**
3. Migrate (5 of 10 by the creator, 5 by another signer). pump.fun funds the 17.58 SOL buyback.
4. The next transaction buys the new pool: **58, 66, 68 SOL (Nov 7); 150, 150, 152, 168 SOL (Oct 16)**; one coin 989
   SOL; 2 of 10 bought nothing more. One of 10 tipped Jito on that buy.
5. The agent then makes 29-30 buys, the last at 315-347 s.

**The exit differs by farm:**

| Coin (day) | Wallets | SOL in | Sells read | First sell | SOL out before 300 s | Net SOL read | Read complete? |
|---|---|---|---|---|---|---|---|
| JAiDny (Nov 7) | 8 | 144.4 | 11 | 140 s (after agent buy 13) | 113.9 | **+5.5** | yes: every token sold by 316 s |
| HZdyLd (Nov 7) | 6 | 86.1 (curve only) | 7 | 21 s (33.5 SOL) | 46.4 | +2.2 | mostly (one wallet's buy missed) |
| 2tQ5Vm (Nov 7) | 8 | 154.2 | 9 | 61 s | 37.3 | not known | no: 72% of the tokens moved to other wallets |
| CRGFKu (Nov 7) | 8 | 152.3 | 8 | 69 s | 30.8 | not known | no: same farm as the row above |
| 5kdsd8 (Nov 7) | 2 | 1,275 | 1 | 2,201 s | 0 | not known | no: tokens handed to hundreds of wallets |
| 4 coins (Oct 16) | 2 each | 236-254 | 1-3 | after the buyback (3 of 4) | 0-4 | not known | no: 28-50 transfers out first |

- **Fees a cycle: 2.2-3.6 SOL** (5.9 and 13.5 on the two biggest). The farm is the creator, so part of that comes
  back as creator fees (not measured).
- **Every pool ends empty:** 0.18-1.7 SOL left in each of the 10, hours later. Whatever went in, including the
  agent's 17.58 SOL, came out again.
- **The one clean read (JAiDny):** 144.4 SOL in, 149.9 out, **+5.5 SOL (+3.8%) in 316 s**, after 3.6 SOL of fees.
  The rest of the 17.58 went to other traders in the pool. One coin is an example, not an average.
- **Sells against the agent:** none landed in the same block as an agent buy. Nov 7 farms sell in steps of 3-8 SOL
  between agent buys, then one big sale (42-73 SOL) at or just after the last buy.
- **Net SOL for the 7 incomplete rows is not a loss.** Those farms pass tokens to other wallets (some to 200+)
  that sell; the script follows only the first wallets.

**How many farms?** Grouping the 10 coins by shared wallets, creators and funders gives 7 groups (three pairs, four
singles). Different habits confirm it: 2 wallets vs 6-8; 58-68 vs 150-168 SOL pool buys; sell during vs after the
buyback; airdrops vs none. Funders traced were all different (5 SOL to 562 SOL sent minutes before), so shared
ownership behind them can't be ruled out. **At least 4 separate operators on Nov 7 alone** (5 coins).

## 4. Is there a trade for us? (prices on Oct 16 coins only)

**The idea:** buy right after the farm's pool buy, sell at ~300 s into the agent's buys, as the farm does.

| Oct 16 coin | Price after the farm's buy vs graduation | Then to 300 s (gross) | From 30 s to 300 s (gross) |
|---|---|---|---|
| 2xMbFW | 9.0x | +28.6% | +27.2% |
| jHU3dP | 7.7x | +14.3% | +13.3% |
| x6xRFg | 7.5x | +18.1% | +16.7% |
| yjioRt | 7.5x | +16.1% | +14.5% |
| **Mean (4)** | | **+19.3% (95% interval +9 to +29%)** | **+17.9%** |

Prices are the pool's reserves at the agent's first buy (~1 s after the farm), at its buy nearest 30 s and nearest
300 s. After 3-5% of round-trip costs: about +14 to +16% a trade on these four. A fifth Oct 16 coin had no pool
buy and no agent buy in its read, so it gives no number.

**Why I don't trust it yet:**

- **It is arithmetic, not skill.** The farm bought ~150 SOL and held. Nobody sold, so the agent's 17.58 SOL
  pushed a ~250 SOL pool up ~14%. The gain exists only while the farm holds.
- **4 coins, one day, one farm style** (2 wallets, ~150 SOL, selling after the buyback). The interval above
  understates the doubt: these are close to one observation.
- **The farm holds ~99% of the coin.** If it sells before us, the price goes to ~0. On Nov 7, 4 of 5 farms sold
  during the buyback: first sale at 21-140 s, and 31-114 SOL out before 300 s. Blinding stops me pricing those, but
  33 SOL sold at 21 s into a pool that size is a large drop by itself.
- **We can't tell the styles apart at the buy.** Every farm opens the same way.
- **Speed:** the 30 s column says the entry doesn't need to be in the first second. That part is fine.

**Verdict: unproven. A lottery where one draw in N is a wipe-out and N is unknown after Oct 16.** Not buildable on
this evidence; cheap to test on paper.

## 5. Proposal for the owner: a frozen paper test (nothing is traded; your call)

- **What it reads:** each day, 12 agent buys spread evenly; keep the farmed coins (under 60 curve signatures before
  the buy) whose farm bought 20+ SOL of the pool in the migration's block.
- **The rule:** buy at the pool's price at the agent's buy nearest 30 s. Sell at the price at its buy nearest
  300 s. Charge 5% round trip. A coin whose 300 s read is missing counts as -100%.
- **The window:** 14 days from the first UTC midnight after your yes, at least 80 coins.
- **The read rule, once, at the end:** PASS if the mean after costs is above 0 and its 95% bootstrap interval's low
  end is above 0, and fewer than 1 coin in 8 lost 50%+. Otherwise NO, and the idea is closed.
- **Cost:** ~40 public-RPC reads a day; no Helius credits. research/farm_probe.py already has the pieces.
- **Blinding:** these are not the rule's coins, but the test would read prices after Oct 17. That needs your
  yes and a line in research/EXPOSURE_LOG.md before it starts. I have not run it.

## 6. What it means for BOOST

- Nothing changes for our trades: the bot never sees these coins, and each pool has its own 17.58 SOL.
- The risk is unchanged from Nov 6: pump.fun gives about half its buyback to farms that return nothing. A fix aimed
  at them (a minimum curve age, a holder count, a delay) could change BOOST for every coin.
- The crowd watch's farmed-share line (research 41-56%) is the right gauge. No sign of a change in 3.5 weeks.

## 7. Limits

- Samples are small: 8-14 coins a day on 9 days; daily shares have intervals of about +-25 points.
- Pools a day uses 29 buys a pool (it was 29-30); non-SOL pools are taken as 14% on every day.
- Only 2 of 10 cycles were followed to the last token. Farm profit is one clean example plus the empty pools.
- Funders were traced one step back. Operator counts are a lower bound on wallet sets, not on people.
- Creator-fee income to the farm was not measured.
- Prices: 4 coins of one day. Entry is taken at an agent buy's reserves, not a simulated fill.

## Files

- research/farm_probe.py: `index`, `census`, `cycle`, `flows` (built, not run), `analyse`.
- tests/test_farm_probe.py: 7 tests (the farmed rule, the daily table, a cycle's summary, prices and the blinding
  guard, operator grouping).
- The data (agent index, census, 10 cycles) stayed in the session's scratch folder.
