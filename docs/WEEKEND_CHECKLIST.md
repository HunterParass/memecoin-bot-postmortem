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

8. **Graduation share.** The scorecard's "graduated after the buy" against the ~87% bar. October's live watches
   showed 75% for the rule as configured. If the week sits well under ~80% over 100+ trades, BOOST as it stands
   loses money.
9. **The small-buy skip.** The "small-buy climbs skipped" line: did the skipped coins graduate and make money (in
   October all 6 did)? This decides whether to turn the skip off.
10. **10x coins.** "10x+ coins per 100": October had 0 in 319 buys; ~0.36 per 100 is what makes a month pay.
11. **Costs.** The "at audited costs" line next to the book's.
12. **pump.fun's Oct 8 release.** The BOOST health line (does every coin still get the 17.58 SOL BOOST?) and the
    paper results after Oct 8: the new "synthetic migration" lets the buy that completes a curve keep buying at the
    new pool's price. Watch whether the result after graduation changes.
13. **The measured-but-off ideas,** each with its own report line: selling at other times (g+30 hybrid, 15/30 s),
    steady vs choppy (now a real 30-minute high), the dead-coin slot rule (50% for 5 minutes), paper vs shadow by exit.
14. **Then decide, one change at a time:** keep the rule as is; turn the small-buy skip off; try the agent-timed
    sale in paper (`memebot set exit_overrides.boost.boost_sell_on_agent_buy=true`); or rethink BOOST if 8 and 10
    both fall short.

## D. Next weekend and later

15. **Telegram:** `memebot telegram-setup --allow-update` (Commands.txt section H).
16. **Unfinished research.** The order-flow study (Ideas #275) and six more live graduation watches were running in
    a cloud session. Their downloads aren't saved in the repo, so they may need a rerun. The study's design is fixed
    in `research/flow_study.py`.
17. **The biggest open lever:** predicting which coins won't graduate. Never-graduates are half the risk, and no
    exit rule has cut them so far.
18. **Real money:** not until `research/LIVE_READINESS.md` says GO (graduation share and jackpot rate both clear their
    bars over 2+ weeks). Its checklist covers the wallet, size, kill switch and the tax export.
