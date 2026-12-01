# Round 9, flowtest: the video's order-flow ideas, frozen now and tested once later

## The answer

1. **Frozen today: six ways to skip a buy**, each fixed before any new buy is looked at: the harsh score C5, the
   score C1, "sellers gone quiet" (no sell in the 5 s before the buy), "price up but fewer new buyers", "one wallet
   holds a big share", and "price rising over 5, 15, 30 and 60 s". Each gets one read, never tuned.
2. **Can't be tested with what the bot records:** flow exhaustion as an exit (the bot doesn't keep the prices after a
   buy it would need), the 3- and 5-minute windows and the SOL flow at the moment of the buy (the bot keeps only the
   last 10 s of trades and a count of buyers), and the top-5 / Herfindahl buyer measures (only in raw trades that are
   deleted after 120 days, with nothing older to set a cut on).
3. **When:** not before Jan 30 2027, and only after certification test 3's verdict is recorded. Best by Feb 18 (some
   raw trades are deleted after 120 days). It needs your yes then, and nothing changes in trading from it.
4. **Power:** about 2,000-3,000 buys. If a skip is as good as the old leads (+2 points a buy), the chance it passes is
   about 1 in 2; a smaller real effect is mostly missed. A fluke passes less than 1 time in 100.
5. **What it means:** a pass earns a paper test, not a live change. A fail means we stop mining order flow.

**Next action for you: none.**

## Files

- `PLAN_TEST.md`: everything fixed before the read: what the bot records, what can and can't be computed, the six
  candidates, the population, the null, the bar, power, the read date, the SHA-256 of each frozen file.
- `features.py`: the six formulas (frozen; standard library only).
- `read_test.py`: the one read. Refuses before 2027-01-30, before test 3's verdict, and without the `REGISTERED`
  file. Prints only verdict lines, never a mean result. Never run on real data.
- `selftest.py`: 59 checks on hand-made inputs, the pre-blind export's features and a fake journal (~15 s):
  `python -I research/quant/round9/flowtest/selftest.py` (scratch: `R9FT_SCRATCH`, else a temporary folder).
- `power.py`, `power_out.txt`: the power table, from the pre-blind spread (~1 min, deterministic).
- `WIRING.md`: the one line that would add `/research flowtest` to Telegram later.
