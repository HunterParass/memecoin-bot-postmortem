# Buy/sell rules, round 2 (Nov 21 2026, Ideas #406)

The owner, Nov 21: "get another few agents running on buy/sell rules (when to buy, when to sell). I find the hybrid
sell specializes in winning but only small wins, so look into which options (including ones we don't use, really
abstract mathematics) may result in better trades. At the very least we can add more research to the bot and look
into it in the future."

Every agent reads this first, then:
- `research/quant/BRIEF.md`: the traps still apply.
- `research/quant/FILTER_ROUND2.md`: the same data rules.
- `research/quant/qlab.py`.
- Round 1's exit work, `research/quant/exits/RESULTS.md`. It tried 376 exit variants and none paid. The hybrid's
  calibration is there.

## Data

- **The days.** All 48 old-history days, Aug 10 - Oct 6. Set `QLAB_HOLDOUT_FROM=2099-12-31`; the holdout is spent.
- **The pool** is known only to g+900 s.
- **The curve** is known to about 4 h after the first 85%.
- **F** (`research/shadow_oct16.csv`, Sep 25 - Oct 16) may check a rule on the bot's own live-recorded paths where it
  has them.
- **Blinding.** Never read the bot's own results after Oct 17.

## The bar, fixed before any agent runs

For an exit or an entry change on today's rule's buys:

1. **Rolling walk-forward.**
   - The folds are the 8 ISO weeks of Aug 17 - Oct 5.
   - Each week's policy, thresholds and models come from earlier weeks only.
   - The out-of-sample weeks are stitched together.
2. **Paired with today's hybrid on the same buys.**
   - Use the same simulator, `research/quant/exits/exitsim.py`, which is calibrated to the replay.
   - Fills come 2 s after each decision, at the audited costs (`qlab.net`), with extra sales charged.
   - The stitched gain must be at least **+1 point a buy**, with its day-resampled 90% interval above zero.
   - It must be positive in at least 6 of the 8 folds.
   - It must hold without the top 1% of trades, and on `ret_look`'s entries where the entry moves.
3. **The variant count** is honest. The interval and the bar are read against it: at many variants, a +1 that
   barely clears means little.
4. **Executable live.** Every decision uses only what the bot knows at that moment. Say what data the live bot
   would need, and its RPC cost.

An entry change, i.e. when to buy, is paired the same way. Changing which coins are bought is the filter round's
job, not this one.

Whatever clears the bar becomes a proposal for a registered forward paper test, like L99. Whatever doesn't clear it
but looks worth watching becomes a **report-only recorder**: the bot records the data, and a later study can read it
once, registered. Each agent says which of its ideas deserve one.
