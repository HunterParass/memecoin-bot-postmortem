# Smart money: is wallet skill persistent, and can following it pay? (Nov 6)

research/smart_money_study.py (public Solana RPC only, read-only, under 2 calls a second; no pump.fun API, no journal,
no keys). The rule was written in the script's docstring before any October wallet or coin was downloaded, and
`freeze` wrote the September ranking to disk before the October step could run. Nothing at or after 2026-10-17 00:00
UTC is read for anything that computes a return: every history query is bounded by an anchor signature from before
the window's end, and the run stops on any signature or transaction stamped at or after the cut.

## In plain English

**No. Following wallets doesn't add an edge for us, neither as a strategy nor as a BOOST filter. Keep `copytrade`
off; nothing to build.**

1. **Skill is partly persistent, but only in rank.** Wallets ranked on September kept roughly their order in October
   (Spearman +0.40, 90% interval [+0.05, +0.68], 23 wallets), but the level fell for everyone. The September top fifth
   made +28% a trade on its own trades and lost 2-14% a trade in October. Persistence lives mostly at the bottom: the
   worst fifth stayed at -33% to -40%. That is the pattern the literature finds wherever skill on a public ledger is
   measured (a few skilled accounts, rank correlations of ~0.4-0.5, the losers most reliable).
2. **Copying the "best" wallets lost money out of sample.** The pre-registered test: the 7 wallets whose September
   trades a follower 2 s behind would have done best (+28.5% a copied trade in September). In October, a follower 2 s
   behind lost **22.8% a trade** (90% interval [-37.0%, -10.0%], 21 trades from the 4 still active) and **25.5% at
   5 s**, at 3% a round trip. Verdict: **NO.** Copying every profiled wallet lost 22-24%. In this sample the delay
   itself cost only 2-5 points; what killed the copy is that September's winners weren't October's.
3. **Followable wallets don't stay put.** 14 of the 37 scored wallets had fewer than 3 October trades; 3 of the 7 top
   wallets had none. Bots rotate wallets, so a list goes stale within weeks.
4. **The industry's lists don't help either.** The biggest pump.fun "wins" are mostly not copyable trades: Bitquery
   found only 26% of $752M in six-figure gains were ordinary trading (51% were sales of tokens received by transfer).
   KOLs and bundlers build wallets so that copiers become their exit. Nobody has published an independent
   out-of-sample test of Nansen's, GMGN's, Cielo's or Arkham's smart-money lists. Those who measured a follower's return
   found it small with no delay (+3% a trade, Luo et al.) or negative with one (a two-minute test: -41% a token).
5. **As a BOOST filter: no lead.** Of F's 957 daytime rule buys, only 23 had one of the 9 September-skilled wallets
   buying in the 300 s before the rule's buy. Skilled traders mostly trade fresh launches, not the 85% zone. Those 23
   had 3 jackpots (13% against 7.7%, p 0.27) but a median of -46% and fewer graduations, and one wallet made 16 of the
   23. This agrees with Ideas #180 and #205: a coin's buyers' records don't predict BOOST's jackpots.

No effect on the edge, the costs, GO timing or sizing.

## 1. What others found

VERIFIED = I read the primary source (paper, abstract page or the repo's own study) in this session. REPORTED = from
press coverage or a secondary summary; the number may be right but I did not see the underlying data or paper.

| Source | What it found | Status |
|---|---|---|
| Our own copy-trading study, Sept 26 (Ideas #70, research/copy_trading_study.py, PROFITABLE_BOTS.md) | 432 called pump.fun coins, wallets picked on the earlier 259, copied on the later 173 (same few weeks): the picked wallets kept winning (+19.7% a trade), but a copy 1 s behind made +2.6%, 2 s -0.2%, 5 s -7.6% (the same as copying random wallets, -7.8%) at ~5.9% a round trip; slow (1 min+) "smart" wallets weren't skilled | VERIFIED |
| Our climb-buyer studies (Ideas #180, #205) | Wallets with the best records among a coin's buyers on its climb to 85% marked WORSE BOOST coins (top vs bottom third -8 vs +31%, -21 vs +8%, -50 vs -35% without each period's best coin): the best records belong to the bots farming the buyback | VERIFIED |
| Barber, Lee, Liu & Odean, "The Cross-Section of Speculator Skill", J. Financial Markets 18 (2014) 1-24 ([pdf](https://faculty.haas.berkeley.edu/odean/papers/day%20traders/Day%20Trading%20Skill%20110523.pdf)) | Taiwan day traders 1992-2006: ranked on one year, the top 500 earn 37.9 bps a day after fees the next year; under 1% of day traders reliably beat fees. Skill persists, but only in a sliver | REPORTED (abstract seen, paper not read) |
| Gómez-Cram, Guo, Jensen & Kung, "Prediction Market Accuracy: Crowd Wisdom or Informed Minority?" (2026, Polymarket; [The Block](https://www.theblock.co/post/398902/skilled-polymarket-traders-are-a-3-minority-and-everyone-else-funds-their-gains-study)) | ~3% of 1.72M accounts are skilled; 44% of the accounts classed skilled in a training sample stay skilled in a test sample (about 10% for active mutual funds by the same method). A critique ([arXiv 2605.02287](https://arxiv.org/pdf/2605.02287)) notes the "skilled" group mixes insiders and the well-informed | REPORTED |
| Zhai, "Public Trader Identity: Adverse Selection and Return Predictability" ([arXiv 2608.04373](https://arxiv.org/abs/2608.04373), Aug 2026) | A DEX that publishes counterparties, 147,113 wallets: wallets ranked by the price move after their orders keep their rank across adjacent 10-day windows (rank correlation 0.52); their live activity raises the out-of-sample R² of 1-second returns. No trading costs, no strategy | VERIFIED (abstract page) |
| Markovich, Hu & Zhang, "Information Processing in a Transparent Market: Evidence from a DeFi Protocol" (Kellogg working paper, 2023, [page](https://www.kellogg.northwestern.edu/academics-research/research/detail/2023/information-processing-in-a-transparent-market-evidence-from-a)) | MakerDAO: "robust evidence of cross-sectional persistence in traders' performance", but followers copy the easy signals (past liquidations), not the informative ones (past loan returns) | VERIFIED (abstract) |
| Luo, Feng, Xu & Liu, "Resisting Manipulative Bots in Memecoin Copy Trading" ([arXiv 2601.08641](https://arxiv.org/html/2601.08641v2), WWW '26) | pump.fun, time-ordered 70/15/15 split: the trades of the wallets it picks average +14%, the estimated copier return is +3% a trade "under realistic market frictions", "a persistent imitation penalty arising from price impact". Its copier (appendix A.6) trades "immediately after" the leader with the same quantity and pays only the curve's price impact: no fees, no slippage, no delay, so +3% is an upper bound for a real follower. The paper's "$500k" is the leaders' profit, not a copier's. It describes how KOLs bait copiers: fresh funded wallets that look independent, launch bundles, bump bots, then a coordinated sale into the copy demand | VERIFIED (v1 and v2 read) |
| Bitquery, reported Oct 22 2026 ([CryptoSlate](https://cryptoslate.com/pump-funs-biggest-winners-may-be-impossible-to-copy-as-752-million-study-exposes-hidden-trading-gap/), [KuCoin](https://www.kucoin.com/news/flash/bitquery-study-reveals-74-of-pump-fun-gains-cannot-be-replicated-by-copy-traders)) | 3,170 pump.fun positions with $100k+ gains (Oct 2025 - Aug 2026, $752.5M): only 26% passed checks for ordinary market trading; 51% came from selling tokens received by transfer (70% of those from creator-linked addresses), 13% looked coordinated; 15 of the 25 biggest gains met wash-loop criteria. A leaderboard's "smart money" P&L is mostly not a trade a follower can copy. Copier returns were not measured | REPORTED |
| A two-minute-delay copy test, TokenPost Oct 20 2026 ([article](https://www.tokenpost.com/news/investing/35409)) | pump.fun, 7.7M wallets: copying big early-buying clusters 2 minutes late lost 41% a token over 93 tokens (median -95%); clusters with good records -11%; one wallet -20% a trade; a neural-net picker -11% a pick. "Did not identify a monetizable trading edge" | REPORTED (testers unnamed) |
| Nansen's own smart-money backtest (2022, [Nansen](https://www.nansen.ai/research/trading-crypto-with-nansen-smart-money)) | Six indicators tried on one data set, the best kept: in-sample, called preliminary by Nansen. Its labels are rolling 30/90-day P&L ranks, so a "smart money" wallet is whoever was lucky or skilled lately. No independent test of the labels was found | REPORTED |
| Apesteguia, Oechssler & Weidenholzer, "Copy Trading", Management Science 66(12) (2020) 5608-5622 ([BSE](https://bse.eu/research/publications/copy-trading)) | Lab market: showing others' success, and above all letting people copy them, makes followers take much more risk | REPORTED |
| CoinGecko 2026, Galaxy Research (late 2025), Pine Analytics (in research/PROFITABLE_BOTS.md) | "73% of pump.fun traders profitable" counts realized profit only; median memecoin holding ~100 s; deployer-funded snipers make 87% of their snipes pay and sell into the first buyers | REPORTED |
| Kamat, sniper cohorts on pump.fun ([arXiv 2607.02795](https://arxiv.org/abs/2607.02795)) | Its author withdrew every number (the buyer records mixed in sells and missed buys). A warning that wallet-cohort results on pump.fun are easy to get wrong | VERIFIED (the withdrawal notice) |

**What the literature adds up to.** Skill on public ledgers is real and partly persistent wherever it has been
measured carefully (Taiwan day traders, Polymarket, a counterparty-public DEX, MakerDAO), but it sits in a few percent
of accounts, it is strongest at the shortest horizons, and nobody who measured a follower's return after delay found
much left (Luo et al.'s +3% with no delay; the two-minute test's losses; our own 2-5 s results). In memecoins the
leaderboards are polluted: most big "wins" are tokens received by transfer or wash loops, and KOLs and bundlers build
wallets precisely so that copiers become their exit. No independent out-of-sample test of Nansen's, GMGN's, Cielo's or
Arkham's smart-money lists was found.

## 2. Our out-of-sample check

### The design (the script's docstring has it in full)

Ideas #70 picked wallets on earlier coins and copied them on later coins of the same few weeks. This check separates
the two by time and asks what a follower actually gets:

- **Wallets.** 98 candidates from September's chain: 81 "general" wallets behind randomly sampled pump.fun curve buys
  (40 random moments, 10 trades each) and 17 "climb" wallets that bought at 80%+ of the graduation price on 14 of F's
  September BOOST coins (Sept 25-30, already read). Only pump.fun's standard SOL curve counts (the kind BOOST trades;
  about half of September's curve trades were Mayhem coins, other quote tokens or other curve settings), only buys of
  0.02 SOL or more, and only wallets that signed their own trade. 17 climb + 40 general wallets were profiled.
- **Positions.** For each wallet and window, its own signatures at 3 random moments; up to 12 of them read until 2
  first buys per moment are found, then topped up to 6 from its newest 2,000 signatures in the window (up to 24 more
  reads). Each position follows the wallet's own token account for 24-25 h: what it paid, what it sold for, anything
  left valued at the coin's price a day later.
- **The follower.** Buys 2 s or 5 s after the leader's buy lands (the curve's state after the last trade in the slots
  up to then) and sells everything 2 s or 5 s after the leader's first sale (on the curve or on PumpSwap); with no sale
  in 24 h, at the price a day later. It skips a buy when the leader already sold, or the curve completed, by the time
  it would land. Everyone pays 3% a round trip (4.7% as a sensitivity).
- **Windows.** Ranked on September 1-30 (formation). Measured on buys of October 1-14 (test), every outcome read within
  25 h, so the last price read is before Oct 16 01:00 UTC.
- **The decisive test, fixed in advance.** The top fifth of wallets by "copyable skill" (the follower's September
  result at 2 s): COPY PAYS only if their October follower result at 2 s has a 90% interval (resampling wallets) above
  0 and the 5 s result is above 0. Persistence is "shown" when the Spearman correlation of wallets' September and
  October results has a 90% interval above 0.
- **The sample, honestly.** 57 wallets, at most 6 positions each a window: this can see a large, broad persistence or
  a large copy edge, not a small one.

### What was collected

| | September (formation) | October 1-14 (test) |
|---|---|---|
| wallets profiled / scored or active | 57 / 37 scored (4+ positions) | 37 / 23 active (3+ positions) |
| positions | 249 (214 of scored wallets) | 137 (129 of active wallets) |
| leader sold within 24 h | 98% | 97% |
| leader's holding time, median (quarter under) | 39 s (15 s) | 58 s (20 s) |
| buy level, median share of the graduation price | 18% | 23% |
| sold on PumpSwap (after graduation) | 7% | 9% |
| follower's buy price vs the leader's, 2 s / 5 s (median) | +0.2% / +0.0% | +0.4% / +1.7% |
| follower skipped (the leader sold first), 2 s / 5 s | 13 / 33 of 249 | 6 / 17 of 137 |

The ranking was frozen at 2026-11-07 01:17:08 UTC (ranking.json sha256 d9c93cf6a3f6b5ee) and the October download
began after it. A cache audit after the run: the latest transaction read is stamped Oct 15 12:58 UTC, the latest anchor
Oct 15 22:59 UTC, none at or after Oct 17 00:00.

### Results (all net of 3% a round trip; 90% intervals resample wallets)

| Group (ranked on September) | Sept leader | Sept follower 2 s | Oct leader | Oct follower 2 s | Oct follower 5 s |
|---|---|---|---|---|---|
| all scored (37 / 23 active) | -0.8% [-6.4, +5.4] | -6.1% [-11.8, +0.1] | -19.3% [-28.1, -10.9] | -21.9% [-31.0, -11.9] | -23.5% [-32.7, -14.1] |
| R1 top fifth, "copyable skill" (7 / 4) | +28.2% | +28.5% | -14.2% [-27.9, -0.5] | **-22.8% [-37.0, -10.0]** | -25.5% [-41.6, -9.5] |
| R1 bottom fifth (7 / 3) | -23.3% | -34.5% | -40.3% | -35.5% | -45.5% |
| R2 top fifth, "smart-money label" (7 / 5) | +29.2% | +21.8% | -2.2% [-20.3, +17.8] | -6.7% [-25.7, +15.4] | -6.2% [-30.1, +20.5] |
| R2 bottom fifth (7 / 4) | -26.5% | -29.5% | -32.7% | -35.7% | -35.0% |
| climb wallets, C (7 active) | | | -27.8% | -31.2% | -35.2% |
| general wallets, G (16 active) | | | -15.4% | -17.4% | -18.3% |

The September columns of the top and bottom fifths are in-sample (that is how they were chosen). Medians tell the same
story: in October the R1 top fifth's copied trade had a median of -13.3% and won 19% of the time; all wallets, -30.4%
and 23%. At 4.7% a round trip every October line is ~1.4 points worse.

**Persistence (Spearman, September vs October, 23 wallets):** leader result +0.40 [+0.05, +0.68] (shown), follower at
2 s +0.39 [+0.04, +0.65] (shown), follower at 5 s +0.34 [-0.05, +0.66] (not shown); win rate +0.42 [+0.07, +0.70]
(reported). The lower bounds sit close to 0: real, but not strong.

**The decisive test:** COPY PAYS needed the R1 top fifth's October 2 s interval above 0 and its 5 s mean above 0. It
was -22.8% [-37.0, -10.0] and -25.5%. **NO.**

Exploratory (not decided on):
- The October fall is not who stayed: the 23 active wallets made -0.5% in September (the 14 that went quiet, -1.3%)
  and -19.3% in October. Their October trades were worse across the board (leader gross median -20% against -4%).
  Whether that was early October's market or chance in a small, clustered sample can't be told here. Either way a
  copier who picked on September would have followed them into it.
- The copy's own cost was small here: the follower's gross result trailed the leader's by a median of 2-3 points at
  2 s and 1-3 points at 5 s, because most of these coins were quiet in the seconds after a buy. Ideas #70 found ~20
  points on busier launches. The cost of copying depends on the coin; the skill not carrying over doesn't.
- Per wallet, the best September wallet (+83% a trade) lost 43% a trade in October; 3 of the 7 R1-top wallets made no
  October trade at all; of the 4 that did, 1 kept a positive leader result.

## 3. The BOOST filter: do skilled wallets in a coin near 85% predict a jackpot?

K = the 9 wallets in the September top fifth by R1 or R2 (5 are in both). For each of F's 957 daytime rule buys (Oct
2-14, research/tail_study.py's population: 75 jackpots of +100% or more, the fixed 300 s sale at audited costs), the
coin's curve trades in the 300 s before the rule's buy (a median of 717 trades) were matched against every signature
of the K wallets from Oct 2 to Oct 14 (8 complete histories; one bot with 30,000 signatures in the window is covered
from Oct 2 18:35, so 28 buys before that miss it). A match counts when it is a K wallet's own curve buy.

| | buys | jackpots | mean | median | graduated |
|---|---|---|---|---|---|
| a K wallet bought in the 300 s before | 23 | 3 (13.0%) | +21.5% | -45.9% | 74% |
| no K wallet | 934 | 72 (7.7%) | +4.2% | +0.4% | 85% |

One-sided Fisher p 0.27, and fewer than the 30 buys the rule needed: **NO LEAD** (pre-registered). One wallet made 16
of the 23 (2 jackpots, mean -8%); the other 7 coins had 1 jackpot. Four of the 9 skilled wallets never bought a rule
coin's climb (three of them made no transaction at all from Oct 2 to 14). The skilled wallets of this sample trade
fresh launches (median buy level 16-19% of the graduation price), so they are almost never where BOOST buys; and
where a September winner did buy near 85%, the coins graduated less often. This repeats Ideas #180 and #205 (the
climb crowd's records, walk-forward, pointed the wrong way).

## 4. What it means for us

- **Copy trading as a strategy: no.** Keep `copytrade` off (Ideas #70 stands, now with a time-separated test). From a
  home PC 2-5 s behind, at 3% a round trip, copying the wallets that looked best a month earlier lost ~23% a trade;
  copying everyone lost ~22%. The literature agrees that followers get little or nothing, and that memecoin
  leaderboards are built from trades nobody can copy.
- **As a BOOST filter: no.** Skilled wallets are rarely in the climb to 85%, and their presence didn't mark jackpots on
  F. Nothing to add to the rule, the report or feature-report.
- **What persistence there is sits at the bottom** (the worst fifth stayed bad), like mutual funds. A "dumb money is
  buying" warning is the only form left untested, and it is weak for BOOST: the climb is a bots' market (Ideas #314)
  and the climb crowd's records already failed both ways (#180, #205). Not worth building now; noted for the backlog.
- **No change** to the expected result a buy, costs, GO timing or sizing.

## 5. Limits

- **Small.** Tens of wallets, at most 6 positions each a window. Memecoin results have enormous spread, so only a
  large, broad effect could show. A few skilled wallets among thousands would not be found by sampling ~100.
- **Who the candidates are.** Sampling trades picks wallets by activity: bots dominate, as they dominate the tape.
  Leaderboards rank by P&L instead; their top names are rare, big and (Bitquery) often not trades at all. A test of a
  vendor's list would need the list as it stood in September, which public pages don't keep.
- **What a position sees.** Only first buys on pump.fun's standard SOL curve, by a wallet that signed its own trade,
  from the wallet's own token account. An operator who buys with one wallet and sells with another looks like a holder
  (valued at the price a day later). Router flows where the trade's "user" is a program address are left out.
- **The follower model.** The price after the last trade in the slots up to the landing, no price impact of its own,
  3% for everything else. Real copy bots also lose landings in the busiest seconds (the BOOST climb especially) and pay
  priority fees to race other copiers, so the model flatters the follower. PumpSwap exits use the trade's own average
  price, a small noise. Delays are converted with the local slot time (~0.31 s a slot in September, ~0.24 s in
  October).
- **Wallet churn.** A wallet with no trades at the sampled moments can't be scored. Bots rotate wallets, so "follow
  this address" is itself a fragile plan; the share that went quiet is reported above.
- **The BOOST check is on F,** which was already read: exploratory. A lead would need a forward registration.
- **Amendments.** The sampling was changed twice before any October data was downloaded (the script's docstring
  dates them): climb candidates from F's September climbs, a 0.02 SOL floor, fewer wallets, and a top-up to 6
  positions after only 7 of the first 26 wallets reached 4.

## Files

- research/smart_money_study.py: the study (steps calibrate, candidates, formation, freeze, test, boost, analyze;
  the pre-registered rules and both amendments in its docstring). Its cache (cache.db) and outputs (candidates.json,
  positions_*.jsonl, ranking.json, boost.json) live in the --data folder, not in the repo. `analyze` re-reads them
  offline in a few seconds and is deterministic (seed 6). A fresh run needs ~4 hours at the public node's pace
  (~1 transaction a second, shared with other users of the same address; it once answered "data allowance used" for a
  minute, which the script now waits out).
- The exploratory lines in section 2 (who went quiet, gross results, per-wallet rows) came from a short scratch script
  over the same positions files; nothing in them changes the verdicts.
