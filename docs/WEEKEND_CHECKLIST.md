# Checklist: Thursday, the long weekend, and the end of the paper week

Most urgent first. Paper trading only throughout; real money stays off.

## A. Thursday at the home PC (in this order)

1. **Read the running bot before you update it.** Run `memebot share` and send Claude the file (or run `memebot report`).
   This is the week's evidence from the old version. The update changes some report lines, so capture it first.
2. **Update and restart:**
   ```
   git pull
   memebot set execution.router=build execution.priority_fee_sol=0.0001 strategies.boost.priority_fee_sol=0.0001
   memebot restart
   ```
3. **Check it came back healthy (2 minutes):** `memebot doctor` shows no red. Then `memebot report` a few minutes
   later shows the bot scanning (BOOST triggers, no errors).
4. **Don't try the optional exits yet.** Changing exits in the middle of the paper week mixes two rules in one
   week's data. Leave everything at its defaults until the week is read (section C).
5. **Make sure the PC runs all weekend:** plugged in, sleep off, Windows Update set not to restart (pause updates for
   a week), and the bot started with `memebot supervise` or the autostart, so it comes back after a crash or reboot.
6. **Security, if not done yet:** revoke the Gmail app password that was pasted into a chat earlier (Google Account
   → Security → App passwords) and make a new one only if you use email reports.

## B. During the long weekend

7. **Nothing to do.** Leave the bot running and the settings alone. If an alert email or Telegram message arrives
   ("BOOST looks different", "graduation share under break-even"), read it, but don't act until you're back.

## C. When the paper week ends (send `memebot share` to Claude)

The questions the week answers, most important first:

8. **Graduation share.** The scorecard's "graduated after the buy" against the ~87% bar. October's 20 live watches
   (final, Oct 8 afternoon): 78% for the rule as configured (32 of 41), 83% without the small-buy skip (45 of 54),
   90% when replayed from the bot's own scans: the replays disagree, so the home PC's real number is the one that
   counts. If it sits well under ~80% over 100+ trades, BOOST as it stands loses money.
9. **The small-buy skip: now the first decision.** The "small-buy climbs skipped" line: did the skipped coins
   graduate and make money? In the live watches the skip dropped 13 coins and **all 13 graduated** (+47% a trade
   on average), so the rule as configured made about -4% a trade after costs there and without the skip about +7%
   (both very noisy). On the 272 October graduates the rule buys, small-buy climbs made +21% a trade against +6%
   for the rest (research/ROUND3.md 21). In Jul-Sep the same coins lost money, which is why the skip exists. Two
   October checks now agree, so my recommendation is to turn it off (it's paper; the report's line keeps following
   these coins and says if turning it back on would help): `memebot set strategies.boost.min_climb_avg_buy_sol=0`
   (then `memebot restart`). Your call: if you'd rather keep this week clean, do it when the week is read.
10. **10x coins.** "10x+ coins per 100": October had 0 in 319 buys; ~0.36 per 100 is what makes a month pay.
11. **Costs.** The "at audited costs" line next to the book's.
12. **pump.fun's Oct 8 release.** The BOOST health line (does every coin still get the 17.58 SOL BOOST?) and the
    paper results after Oct 8: the new "synthetic migration" lets the buy that completes a curve keep buying at the
    new pool's price. Watch whether the result after graduation changes.
13. **The measured-but-off ideas,** each with its own report line: selling at other times (g+30 hybrid, 15/30 s),
    steady vs choppy (now a real 30-minute high), the dead-coin slot rule (50% for 5 minutes), paper vs shadow by exit.
13b. **Oct 10, after two weeks:** the skip is off (confirmed by the bot: 112 coins, 90% graduated, +24%). Next
    change, my recommendation: the g+30 hybrid exit in paper (`memebot set exit_overrides.boost.boost_hybrid_at_s=30`,
    then `memebot restart`): +10 points a trade on our coins, ahead in every October set (research/ROUND3.md 23).
14. **Then decide, one change at a time:** keep the rule as is; turn the small-buy skip off; try the agent-timed
    sale in paper (`memebot set exit_overrides.boost.boost_sell_on_agent_buy=true`); or rethink BOOST if 8 and 10
    both fall short.
14b. **Oct 13, back at the home PC:** `git pull` and `memebot restart` turn on the agent-timed sale (confirmed on a
    fresh day, +1.06 points a graduate, Ideas #310; its report line is paper vs shadow by exit). Then, before
    anything else, `memebot export-shadow shadow_oct11.csv` and send the file (#307's last test). Judging the hybrid
    at 15 s stays off: the report's "selling at other times" line keeps measuring it (#283).

## D. Next weekend and later

15. **Telegram:** `memebot telegram-setup --allow-update` (Commands.txt section H).
16. **Done overnight:** the order-flow study (Ideas #275) failed both pre-registered tests, so there's no flow exit;
    nine more live watches were resolved (above). Still measuring in your report: the spike take-profit (#281).
17. **The biggest open lever:** predicting which coins won't graduate. Never-graduates are half the risk, and no
    exit rule has cut them so far.
18. **Real money:** not until `research/LIVE_READINESS.md` says GO (graduation share and jackpot rate both clear their
    bars over 2+ weeks). Its checklist covers the wallet, size, kill switch and the tax export.
