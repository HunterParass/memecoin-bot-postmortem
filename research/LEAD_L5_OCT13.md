# L5: the hybrid's 30 s sale timed to the buyback agent's buy (pre-registered Oct 13, Ideas #312)

Written and committed before any of the g+28..g+46 trades below were downloaded and before L5 was computed on any
data. Nothing here may be re-tuned after the results are seen; anything added later is marked as added.

## Why

L3 (research/LEADS_OCT13.md) confirmed that the 300 s sale does better landing just after one of pump.fun's buyback
agent's buys (+1.06 points a graduate, +1.96 a coin it sells: each agent buy lifts the price ~1.9% for ~3 s). It only
touches the coins the hybrid holds to 300 s. The hybrid sells the others at g+30 (under 1.1x the graduation price):
45 of the 98 the rule bought on Oct 12's fresh day, 68% on Oct 4-7. The agent buys every ~12 s from graduation, so
the same timing may help that sale too. The risk is the wait: these coins are sliding, and waiting up to 12 s for the
agent's next buy can cost more than its lift. This test measures which wins.

## The rule and the comparison

- **L5:** a coin the hybrid sells (its 1-s close at g+30 under 1.1x the nominal graduation price) is sold instead at
  the first buy of the buyback agent at or after g+30 s, filled at the first pool trade 2 s or more after it (the bot
  reads the pool every 2 s), at the latest at g+42 s (one agent cycle), then at the 1-s close.
- **Against:** the hybrid's sale as every study prices it (research/stop_loss_study.exit_of): decided at g+30, filled
  at the 1-s close at g+32.
- **Pricing** as L3 (research/agent_sale_validation.py, margin_study's pool): the pool rebuilt trade by trade from the
  buy that completes the curve (constant product on real + 17.585 virtual SOL, k growing by the tier's LP fee, the
  agent's tokens burned), our sale priced at that moment's state less its fee tier; a 0.053 SOL stake bought at the
  rule's fill. Block time fitted on the slot as margin_study does.
- **The agent:** as L3: flow_study.pool_of on the g-2..g+31 tape (the downloader's stored pick) for B; margin_study's
  for A.
- **Measured:** the change in points of the stake a graduate (coins the hybrid holds count 0), before costs (the same
  for both: one sale either way), with a bootstrap 90% interval (coins resampled 5,000 times, seed 1).

## Data

- **B, primary (fresh):** F1 (data/fresh_oct13: Oct 12 01:51 - Oct 13 00:37 UTC) graduates the bot's rule buys (V4,
  nominal) that the hybrid sells at g+32; their pool trades g-2..g+31 (on disk) joined with g+28..g+46 (to download
  after this file is committed: research/agent_hybrid_validation.py download). The pool is rebuilt from its start.
  A coin whose two spans don't join (the g+28.. window incomplete) is left out, counted.
- **A, secondary:** the 55 tapes of #263 (data/wallets, data/agent; every trade g-120..g+450, Oct 4-6), the coins the
  hybrid sells at g+32. The agent's rhythm was found on these tapes, but L5 (the 30 s sale) was never computed on them.

## Verdicts (fixed now; the same rules as research/LEADS_OCT13.md)

- **CONFIRMED (switch on in paper):** the mean change a graduate is above 0 on B AND on A, AND the 90% interval of B
  and A pooled is above 0.
- **CONSISTENT (keep measuring):** above 0 on both, the pooled interval crosses 0.
- **INCONCLUSIVE (keep measuring, don't switch on):** above 0 on B, at or below 0 on A.
- **REJECTED:** at or below 0 on B.

Reported, not decided: a g+36 deadline instead of g+42; L5 only on coins at 0.8x+ at g+30 (a fast slider may lose
more by waiting); the wait from g+30 to the fill; the share sold on the agent's buy vs at the deadline.

Power (not a criterion): ~45 coins sold on B with ~5 points of noise a coin gives an interval of about +-1.3 points a
coin sold (~+-0.6 a graduate). The lift is ~+1.9% of the sale; what the slide costs during the wait is unknown.

## RESULTS (added Oct 13, after the run; nothing above was changed)

`python research/agent_hybrid_validation.py analyse`. Method check first (#263's 39 hybrid-sold tapes cut to B's
spans vs the full rebuild): median difference 0.000 points, 90% within 0.53, the same sale on 34 of 39 (the rest a
~0.5 s clock edge at g+30).

| Set | Coins the hybrid sells | Filled after g+30 (median) | A coin it sells | A graduate |
|---|---|---|---|---|
| B, F1 (Oct 12) | 41 (30 on the agent's buy, 11 at g+42) | 10.3 s | +1.37 [-1.21, +4.02] | +0.60 [-0.54, +1.78] |
| A, #263's tapes (Oct 4-6) | 39 (27 / 12) | 10.5 s | -3.94 [-7.61, -0.44] | **-2.79 [-5.56, -0.33]** |
| Pooled | | | | -0.65 [-1.95, +0.51] |

**Verdict: INCONCLUSIVE (keep measuring, don't switch on):** above 0 on B, below 0 on A. Not adopted.

Why: the hybrid sells sliding coins, and L5 sells them ~8 s later (10 s after g+30 against the hybrid's 2 s). The
agent's lift (~1.9%) is smaller than what a slide can take in 8 s: on Oct 4-6 (deeper slides: median 1.02x the
graduation price at g+30) a few coins fell hard during the wait (median -0.08 points, mean -3.94); on Oct 12 (median
1.13x at g+30) the wait paid a little. The 300 s sale (L3) is different: by then the price moves slowly and only the
lift matters. Reported, not decided: a g+36 deadline (mostly no agent buy in time) -0.59 [-1.39, +0.28] a graduate on
B; L5 only on coins at 0.8x+ at g+30 +0.84 [-0.09, +1.79] on B (one set, chosen after nothing; a lead at most).
