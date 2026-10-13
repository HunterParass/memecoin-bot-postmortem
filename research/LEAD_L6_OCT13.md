# L6: buy the graduates already strong at 30 s, sell into the buyback at 300 s (pre-registered Oct 13, Ideas #313)

Written and committed before the strategy below was computed on any data. Nothing here may be re-tuned after the
results are seen; anything added later is marked as added.

## Why

The bot's only entry is on the curve at 85-97%, and one buy in seven to ten never graduates (-80% each): that is
most of the risk. The hybrid exit holds the graduates that are already at 1.1x+ their graduation price 30 s after
graduating, because they tend to keep rising through the buyback (most of October's 3x+ coins were at 1.1x by 30 s).
If that holds, buying those coins at g+30, after graduation, is a second entry with no never-graduate risk, open to
every buyback graduate (the curve rule catches under half of them). Buying right after graduation in general loses
(research/BEYOND_BOOST.md: buyers after graduation are the farm's counterparty), so the question is whether strength
at 30 s turns that around.

## The rule

- **Universe:** every graduate the bot's scanner could trade: SOL-quoted, with the buyback (not Mayhem), 60 s+ on
  the curve (research/leads_validation_study.load_set's filter), whether or not the curve rule bought it.
- **L6:** if its 1-s close at g+30 is 1.1x+ the nominal graduation price, buy at the 1-s close at g+32 and sell at
  the 1-s close at g+300.
- **Costs:** 3.0% a round trip (PumpSwap's 1.25% each way at these market caps, ~0.0001 SOL a transaction and the
  account close on a 0.05 SOL trade, ~0.1% impact; research/COSTS.md and the Oct 13 fork rehearsal, Ideas #311).
- **Measured:** the mean return a trade after costs, with a bootstrap 90% interval (coins resampled 5,000 times,
  seed 1); also the median, the share above 0, the mean without the best 2% of trades, and the trades a day.

## Data

- **B, primary (fresh):** F1, Oct 12 01:51 - Oct 13 00:37 UTC (data/fresh_oct13).
- **C (fresh):** research/postgrad_fresh_study.py's 90 study coins, Oct 9-10 (data/postgrad_fresh).
- **A:** the Oct 4-7 sets (data/cliff, cliff_oct6, cliff_oct7). Not fully out of sample: the hybrid's 30 s and 1.1x
  were chosen on these coins (as a hold rule, not an entry).

## Verdicts (fixed now)

- **PROMISING (build it as a shadow line, no trading):** the mean after costs is above 0 on B with its 90% interval
  above 0, AND above 0 on A and on C.
- **NO:** the mean after costs is at or below 0 on B.
- **WEAK (record, nothing to build):** anything else.

Reported, not decided: the coins the curve rule didn't buy alone (the trades L6 would add); the sale timed to the
agent's buy (L3: +1.26% of the sale on average) added to the exit; 1.2x and 1.3x bars instead of 1.1x; by day.
