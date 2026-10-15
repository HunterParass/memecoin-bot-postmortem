# Outside review, Oct 15 (ChatGPT, read-only, at commit e7e320f), checked against the code

The reviewer read the docs and code, ran nothing, and left the held-out data alone. Each finding below was checked
against the files it cites; all nine hold. What each means for us and what we do about it:

| # | Finding (short) | Checked | Matters for | What we do |
|---|---|---|---|---|
| 1 | The real-money gate, the size line and the break-even replay the 300 s sale, not the hybrid + agent-timed sale the bot trades (cli.boost_book passes only the stop, the sale time and the time stop; Ideas #301 noted it, never fixed) | holds | the go/no-go itself | **Done Oct 15:** each closed shadow trade also gets a result under the bot's exits (the hybrid), from its stored 1-second path, else its candles; the gate, scorecard, break-even, size line and live-check read it (tests/test_policy_results.py). The agent-timed sale isn't in it (it needs the agent's buys; ~+1 point, so the numbers stay a little conservative) |
| 2 | The break-even bar is an estimate (measured from 5 graduates and 3 never-graduates) but the scorecard treats it as fixed: only the graduation share gets a +- | holds | reading "85% vs ~86% needed" | **Done Oct 15** with finding 7's score: the report's "day-resampled" line (whole days resampled together: the share, both means, the break-even) |
| 3 | The agent-sale validation picks the agent wallet partly from trades after the sale decision (agent_sale_validation.identify uses g+285..312) | holds | #263's +1.06 | Small: its early-only sensitivity was +1.02 [+0.19, +1.92]; the bot itself detects the agent by supply, not by wallet. Read the agent sale's own paper fills when the export comes |
| 4 | Paper sleeps for its latency, then fills at the price from before the sleep (execution/paper.py): a falling price never costs paper anything | holds | paper's optimism, most in dumps and for the agent's ~3 s lift | **Done Oct 15:** paper re-reads the coin's price on-chain (curve or pool) after its latency and fills against that (tests/test_paper_requote.py) |
| 5 | Trades over an hour keep only their first 15 minutes of 1-s prices (PATH_MAX_WINDOW_S, EARLY_PATH_S), so the 2 h never-graduates fall back to candle prices | holds | the never-graduates' loss, the biggest number in the break-even | **Done Oct 15:** the 2 h curve sale is priced on the curve's own trades (a curve's price moves only when someone trades, so the last trade before the sale is what a sale gets then); one lookup a trade, the gate uses it, and the report's "never-graduates' time-stop sales" line shows it beside the candle price (tests/test_policy_results.py). Our own impact on a dead curve (~0.05% at our size) stays inside the book's cost allowance |
| 6 | The night skip has the thinnest evidence of the adopted rules, and the export plan had dropped the original interval and let a search over other hours stand in for it | holds (my wording) | the night decision | Fixed Oct 15, before the export exists: one primary test, the Oct 10 rule unchanged; other hours reported only (research/STATUS.md) |
| 7 | Far more than ~300 tests were run (an 1,800-rule sweep, 1,080 combinations, a 29-cell hybrid grid); the gate is consulted again and again at one standard error | holds | how much to trust a GO | **Report score built Oct 15** from the reviewer's spec (memebot/strategy/certify.py): a betting score on whole days (mixture of bets 1/16..1/1024, GO at 1/alpha_j with alpha_j = 0.05/(j(j+1)), 14 days and 1,000 buys, the last 14 days positive, an 8-stake daily loss budget), its test starting at the first midnight after the pull and renewed when the settings change; plus whole-day resampled intervals for the graduation share, the mean and the break-even (finding 2). In `memebot report` next to the current gate, which still decides. A zero-edge simulation stays under the false-GO bound (tests/test_certify.py) |
| 8 | The bankroll study pools 270 graduates with only 9 never-graduates (mean ~-67%, vs ~-81% elsewhere: ~2 points a trade worse) and leaves out the kill switch and overlapping positions | holds | the bankroll table (#298) | Note it there; rerun with the export's never-graduates |
| 9 | Live: an urgent sale goes out when the simulation is unavailable (only the static route checks remain); without the transaction's record, a fill is measured from the whole wallet while other exits run at the same time | holds | real money only | Before real money: the urgent fallback for sales only, logged loudly; the wallet fallback serialized (or the fill left unknown) so two trades can't blur each other |

The reviewer's three new test ideas (decisions unchanged by future data; outcomes collected for every eligible
buy, the unresolved ones booked as total losses; the result without each of the five biggest launch operators) are
sound and go in Ideas.txt as leads.

## The reviewer's dry run of its go/no-go (Oct 15), checked

On research/shadow_oct2.csv (the only trade-level file in the repo): 169 buys, +14.872% a trade, 90.5% graduated,
+5.48% without the best coin, score 1.686878 on the 6 whole days: all reproduced exactly here. Its own verdict:
insufficient data (6 days, 152 buys), as designed. At a zero edge its simulated test said GO in 0.03% of two-year
runs. Its time-to-GO table is optimistic for two reasons it partly states: it resampled only 6 days (their spread is
about half a single trade's, so the bad swings are missing) and ran at that week's 25 buys a day (the shadow book now
records ~100). It found a real weakness in its own design, which our version shares: tests that renew on a timer,
each needing a higher bar, leave a chance of never passing even with a real edge. To revisit once real data is in:
one test per settings version instead of a 90-day timer. Its break-even share on that week: ~75%, 95% range 69-83%.
