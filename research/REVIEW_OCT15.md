# Outside review, Oct 15 (ChatGPT, read-only, at commit e7e320f), checked against the code

The reviewer read the docs and code, ran nothing, and left the held-out data alone. Each finding below was checked
against the files it cites; all nine hold. What each means for us and what we do about it:

| # | Finding (short) | Checked | Matters for | What we do |
|---|---|---|---|---|
| 1 | The real-money gate, the size line and the break-even replay the 300 s sale, not the hybrid + agent-timed sale the bot trades (cli.boost_book passes only the stop, the sale time and the time stop; Ideas #301 noted it, never fixed) | holds | the go/no-go itself | Build: the shadow book scores each trade under the exits the bot actually uses, from its second-by-second path where it has one |
| 2 | The break-even bar is an estimate (measured from 5 graduates and 3 never-graduates) but the scorecard treats it as fixed: only the graduation share gets a +- | holds | reading "85% vs ~86% needed" | Build: a day-block bootstrap of the net mean (share, both group means and costs resampled together); the gate already uses the mean, the scorecard line should too |
| 3 | The agent-sale validation picks the agent wallet partly from trades after the sale decision (agent_sale_validation.identify uses g+285..312) | holds | #263's +1.06 | Small: its early-only sensitivity was +1.02 [+0.19, +1.92]; the bot itself detects the agent by supply, not by wallet. Read the agent sale's own paper fills when the export comes |
| 4 | Paper sleeps for its latency, then fills at the price from before the sleep (execution/paper.py): a falling price never costs paper anything | holds | paper's optimism, most in dumps and for the agent's ~3 s lift | Build: paper re-reads the price after its latency |
| 5 | Trades over an hour keep only their first 15 minutes of 1-s prices (PATH_MAX_WINDOW_S, EARLY_PATH_S), so the 2 h never-graduates fall back to candle prices | holds | the never-graduates' loss, the biggest number in the break-even | Check: score those exits from the curve's reserves at the time stop (what a sale would really fetch), report beside the candle price |
| 6 | The night skip has the thinnest evidence of the adopted rules, and the export plan had dropped the original interval and let a search over other hours stand in for it | holds (my wording) | the night decision | Fixed Oct 15, before the export exists: one primary test, the Oct 10 rule unchanged; other hours reported only (research/STATUS.md) |
| 7 | Far more than ~300 tests were run (an 1,800-rule sweep, 1,080 combinations, a 29-cell hybrid grid); the gate is consulted again and again at one standard error | holds | how much to trust a GO | Next outside task: a go/no-go procedure that accounts for repeated looks |
| 8 | The bankroll study pools 270 graduates with only 9 never-graduates (mean ~-67%, vs ~-81% elsewhere: ~2 points a trade worse) and leaves out the kill switch and overlapping positions | holds | the bankroll table (#298) | Note it there; rerun with the export's never-graduates |
| 9 | Live: an urgent sale goes out when the simulation is unavailable (only the static route checks remain); without the transaction's record, a fill is measured from the whole wallet while other exits run at the same time | holds | real money only | Before real money: the urgent fallback for sales only, logged loudly; the wallet fallback serialized (or the fill left unknown) so two trades can't blur each other |

The reviewer's three new test ideas (decisions unchanged by future data; outcomes collected for every eligible
buy, the unresolved ones booked as total losses; the result without each of the five biggest launch operators) are
sound and go in Ideas.txt as leads.
