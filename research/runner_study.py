"""Let the jackpots run? Holding BOOST graduates for hours instead of selling at the buyback (Oct 11, Ideas #308)

Your observation: the paper journal's +1,220% coin was held almost 24 h (time-stopped at the next start-up, the
computer had been off) and another coin held ~6 h made ~+200%. Is that luck, or would holding winners longer pay?

What we already knew (read before this):
  #177 selling 420 s-1 h after graduation is worse than 300 s; #189 a 20% runner slice for 1-4 h: noise, mostly
  worse (Sept); #249 "2x+ at the sale, 20% trail" to 900 s: +9/+4 in sample, -2.8 out of sample; #244 the cliff:
  ~6 min after graduation the farmers dump (median coin 0.11x the graduation price at 30 min, 0.07x at 6 h,
  BEYOND_BOOST.md 2); the Oct 9 report: 11 trades left open while the computer slept lost 0.27 SOL net. And the first
  week's 10x coin, SI, made +1,593% in the shadow book, which sells at 300 s: that jackpot was made by 300 s.

PRE-REGISTERED (Oct 11, before any 24 h result for these policies was computed)
  Sets
    O24  the rule's buys among the Oct 4-5 graduates with 24 h of 1-minute prices (data/market_map) and 1-second
         prices around graduation (the October rule sets, research/longwin_study / skip_oct_study)
    S24  the home PC's shadow book graduates, Sept 25 - Oct 2 (research/shadow_oct2.csv, 153), and the live watches'
         graduates (46), with 24 h of 1-minute prices downloaded for this study (data/runner/)
  Baseline B   today's exit: at graduation + 30 s sell unless at 1.1x+ the graduation price, then sell at + 300 s
               (research/stop_loss_study.exit_of), filled 2 s late
  Policies     all start at B's sale (time t_s, price p_s); the held part sells at a 1-minute close
    H(h)       hold 100% to h after graduation, h = 1 h, 6 h, 24 h (the "computer was off" case)
    S20(h)     sell 80% at t_s, hold 20% to h = 1 h, 6 h, 24 h
    C20(k)     as S20(24 h), but only on coins with p_s >= k x the graduation price, k = 1.5, 2, 3
    T20        as C20(2), plus a 50% trailing stop on 1-minute closes from the slice's high, at the latest 24 h
  Costs        the held part pays one more sale: 1.25% fee + 1% slippage (2.25 points of the part)
  Metrics      change in points a graduate vs B (and per buy at 85% graduating); median change; slices ending at
               3x+ / 10x+ their sale price; bootstrap 90% interval (coins resampled); each half by graduation time;
               growth: mean log(1 + f x r) at f = 2% and 5% of the bankroll vs B
  Descriptive  the runner rate: share of graduates whose best 1-minute close in 24 h is 3x+ / 10x+ p_s, and the
               share still there at 24 h (a hold gets the close, not the best)
  Verdict      a policy is a lead only if it gains in both halves of O24 with the interval's low end above 0, AND
               doesn't lose on S24. Otherwise B stays.
  Second question (features at the sale, research/runner_features_study.py): fixed in that script's docstring.

RESULTS: below, after the runs.
"""
