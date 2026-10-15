# T: who is buying the climb, the pump.fun app or bots? (pre-registered Oct 14, Ideas #314)

Written and committed before any transaction below was downloaded for S or W and before anything was computed on
them. Nothing here may be re-tuned after the results are seen; anything added later is marked as added.

## Why

Asked to compare the best coin filters online with ours. The trading terminals' filters (Axiom's Final Stretch,
GMGN, Mobula's labels: top-10 and dev holdings, snipers, insiders, bundlers, socials, smart wallets, deployer tiers)
are numbers we already record or tested on our own coins at chance (#172, #180, #205, #256, #307; Ideas #5's bundle
graph is what #256 tested). One published predictor is new to us: Marino et al. (arXiv 2602.14860, 655,770 pump.fun
launches, Sept 2025) condition graduation on the SOL in the curve and on tau, the share of a coin's trades made
through the pump.fun website rather than by programs calling the contract directly. At 100 virtual SOL (about 76% of
the graduation price, just under our 85% buy) the coins with tau above 0.3 graduated 74.8% against 63.8% for all:
the coins under it about 36% (from their Table 2: 6,417 coins, 4,611 above; the column is headed "isBot>0.3" while
the text defines tau as the non-bot share, so the direction is the text's). The study is from before BOOST and
its labels did not hold on later data in an audit (arXiv 2607.02823), so it is a lead, not a finding. Their strongest
predictor, few trades to reach a level, is our small-buy climb (#203), which flipped direction in October.

## The feature (fixed now)

From each curve trade's transaction (public RPC, getTransaction), for the coin's own pump.fun TradeEvent:

- **APP:** the pump program is called at the top level of the transaction (not from another program), the event's
  `track_volume` is true (pump.fun's volume tracking for its token incentives) and nothing is paid to a Jito tip
  account. This is what the pump.fun app's own buys look like (a 75-trade look at Oct 4-6 graduates outside S and W:
  `buy_exact_sol_in`, volume tracked, no tip, no fee transfer). Only buys carry `track_volume`, so the share is
  over buys.
- **ROUTED:** the pump program is reached through another program (trading terminals, bot routers): 55 of the 75.
- **DIRECT:** the rest (the contract called directly, without volume tracking or with a tip).
- **tau_app** = APP buys / classified buys, over the coin's last 30 curve buys before our buy (the shadow book's buy
  time on S: trigger + minutes_to_buy; the fill on W), looking back at most 10 minutes. Fewer than 10 buys
  classified: missing.

## Data

- **S:** research/shadow_oct2.csv, the rule's closed buys Sept 25 - Oct 2: 169, 16 never graduated. Result: ret_pct.
- **W:** the live watches Oct 6-11 (research/nevergrad_entry_study.watch_rows): 55 buys, 9 never graduated. Result:
  the paper exit minus 4.6 points.
- Both exactly as research/nevergrad_entry_study.py reads them, so the test is the same one #307's leads faced.

## The lead and the verdicts (fixed now; #307's rules)

- **T1:** flag the coins with tau_app in the bottom third of the set's own values (the cut from the values alone,
  labels unseen). Direction from the paper: less app buying, fewer graduate.
- **Tests:** never-graduate share flagged vs the rest, one-sided Fisher p; skip value (points a trade over all buys
  if the flagged coins are skipped) with a bootstrap 90% interval.
- **PASSES THE SCREEN:** Fisher p < 0.05 AND skip value > 0 on S AND on W. Then the bot records tau_app at every
  trigger and the shadow book gets a "skip low app share" variant, cut fixed from S and W pooled; it trades nothing
  until the home PC's own data (F) passes #307's F rule (p < 0.05 / 8 and the skip value's interval above 0).
- **PLAUSIBLE:** p < 0.05 and skip value > 0 on one set, the same direction on the other: record it, no variant.
- **NO:** anything else. Nothing is built.

ADDED Oct 14 before the download (writing the script): the bottom-third cut is the value a third of the way up the
set's sorted values (index n//3 - 1), coins tied at it flagged too; a top-third read mirrors it.

Reported, not decided: tau_app as a number (AUC for never graduating, permutation p); the paper's own cut (tau_app
under 0.3); the ROUTED and DIRECT shares and the share with a Jito tip (top third flagged, both directions shown,
exploratory only); the same over the last 15 buys.

Power (not a criterion): 16 and 9 never-graduates. Only a lead that catches most of them while flagging few graduates
can pass; a fail means "not big", not "nothing". The paper's gap (36% vs 75% graduating at 100 virtual SOL) would be
big.

  python research/trade_source_study.py download     # the transactions (public RPC, resumable, ~1 h)
  python research/trade_source_study.py              # the tables

## RESULTS (run once, Oct 15-16, after the download of all 224 coins finished; nothing above changed)

    python research/trade_source_study.py     # full output: below, abridged

- 7,849 curve trades classified: ROUTED 77%, DIRECT 19%, **APP 4%** (buys: 5,277 routed, 1,056 direct, 305 app);
  9% Jito-tipped. The climbs the rule buys are traded almost entirely by terminals and bots: the median coin's
  tau_app is 0.00 on both sets.
- **T1 (pre-registered), S:** tau_app bottom third (<= 0.000, ties flagged: 96 of 167) never graduated 8/96 (8%) vs
  8/71 (11%), Fisher p 0.817; skip value -14.2 points a trade [-34.5, +1.4].
- **T1, W:** bottom third (<= 0.000: 38 of 55) never graduated 6/38 (16%) vs 3/17 (18%), p 0.722; skip value -8.0
  [-20.3, +3.4].
- **VERDICT: NO.** Wrong direction on both sets (the flagged coins did better), nothing near p < 0.05. Nothing built.
- Reported only: tau_app AUC 0.52 on both (permutation p 0.73, 0.76); the paper's own cut (under 0.3) holds 156 of
  167 and 55 of 55 coins, so it can't separate ours. Exploratory shares disagree between the sets (S: a high
  routed share / low direct share did worse, p 0.07-0.08; W: the opposite, the low routed share did worse); app_15's
  p 0.048 on S comes with a negative skip value and the reverse direction on W. With eight looks a set, that's noise.

What it means: the paper's predictor was measured on all launches at 76% of the graduation price, when the
pump.fun app still traded them. By 85%, the coins BOOST buys are a bots' market, so there is almost no app share to
read. Closed; #314's line in research/STATUS.md is struck.
