# Runbook: running memebot at home

Updated Oct 26, 2026. This is the short, current guide for the owner. It replaces the old "NEXT TIME AT THE HOME PC"
notes at the top of Ideas.txt. Commands.txt lists every command. research/STATUS.md says where everything stands.
The bot trades paper (fake) money until section 6 is done.

**Before any command:** open Command Prompt (not PowerShell) and type:

```
cd %USERPROFILE%\ClaudeBot
.venv\Scripts\activate
```

The prompt shows `(.venv)` when it worked. Times on this page are UTC, the bot's clock. In Eastern time, 00:00 UTC is
8 pm the evening before until Nov 1, then 7 pm.

---

## 1. When the PC is back (in this order)

Only one computer may run the bot at a time.

1. **Stop the laptop's bot first, before you turn the PC on.** Click its window, press Ctrl+C and wait for "memebot
   stopped". The PC's autostart starts its own bot at boot, and two bots fight over Telegram. If you installed the
   autostart on the laptop, remove it there (use an Administrator PowerShell if you installed it with `-AtStartup`):
   ```
   powershell -ExecutionPolicy Bypass -File scripts\windows\uninstall-autostart.ps1
   ```
   Leave the laptop's data folder where it is. Don't open it (section 5).
2. **Turn the PC on.** If the old bot starts by itself, that's fine.
3. **Update, by hand, this one time.** The PC's copy is older than Oct 26. It has no `memebot update` yet, and its old
   update-memebot.bat would install whatever the branch holds, unseen. Ask Claude for the hash to install. Then:
   ```
   git fetch origin
   git diff --name-only HEAD <hash> -- .env config.yaml data
   ```
   The second command must print nothing. If it prints a file name, stop and tell Claude. Otherwise:
   ```
   git merge --ff-only <hash>
   ```
   Then install the libraries this version needs, exactly as tested, each file checked against its hash (the
   update brings `requirements.lock`). Stop the bot first (Ctrl+C in its window, wait for "memebot stopped"; Windows
   can't replace a library a running bot holds), then, in the ClaudeBot folder:
   ```
   .venv\Scripts\activate
   pip install --require-hashes --only-binary :all: -r requirements.lock
   pip install --no-deps --no-build-isolation -e .
   ```
   Both must end without an error (checked on Windows for Python 3.11-3.14). If one fails, stop and send Claude its
   last lines; don't install another way.
   Now restart Windows once (Start > Power > Restart). The autostart brings the bot back on the new code, its
   supervisor included. No autostart? Double-click `scripts\windows\start-memebot.bat`. Then check:
   ```
   memebot update
   ```
   It should say "The bot is up to date." From now on, update only as in section 4.
   **What the update starts:** a new certification test from the next 00:00 UTC, the buy-level test's window and the
   give-up test's data. Any setting you need to change (like step 4's fallback), change it before that 00:00 UTC:
   then the certification starts one new test, not two.
4. **Health check:**
   ```
   memebot doctor --net
   ```
   - OK and NOTE lines are fine. Each FIX line needs you or Claude.
   - The Network part should end with "Everything the bot uses is reachable."
   - If "pump.fun coin board" says "BLOCKED by Cloudflare's browser check", run `memebot chain-scan` (10 minutes).
     If it says the feed works: `memebot set strategies.boost.scan_source=fallback`, then `memebot restart`.
   - "HEARTBEAT_URL: not set" is a FIX: set up healthchecks.io (README.md, "Get told when the PC is off").
   - `memebot net-check` runs the network part alone.
5. **Telegram, only if needed.** Send `/status` from your phone. If it answers, skip this step. If it doesn't, or
   doctor shows a FIX under Telegram:
   1. Stop the bot: Ctrl+C in its window. If it runs in the background, in an Administrator PowerShell:
      `Stop-ScheduledTask -TaskName memebot`.
   2. Run `memebot telegram-setup --allow-update`.
   3. It shows a link like `https://t.me/<your bot>?start=<code>`. Open it on your phone within 3 minutes and press
      Start. Only that message pairs. Each run makes a new code.
   4. Start the bot again (`start-memebot.bat`, or `Start-ScheduledTask -TaskName memebot`). Send `/status`.
6. **Check the Oct 19 redeploy alert.** pump.fun upgraded its curve and PumpSwap programs on Oct 19, ~17:47 UTC.
   Search your email and Telegram for "pump.fun redeployed".
   - Found (on Oct 19, or within an hour of today's start if no bot ran then): good. The hourly program watch works.
   - Not found an hour after the PC's start: tell Claude, and check `memebot status`.
   The live path itself was checked on Oct 26 and still works (research/LIVE_PATH_OCT26.md).
7. **What to send Claude: only the doctor output.**
   ```
   memebot doctor --net > doctor.txt
   notepad doctor.txt
   ```
   Since the Oct 26 update, doctor shows no results in paper mode. If you ever see a line with an average, a win
   rate or a % result in it, delete it before sending. Save and send the file. Never send `memebot report`, `memebot
   share`, an export (.csv), the dashboard or a screenshot of results until the tests in section 3 have read.

---

## 2. Every day and every week

**Every day (2 minutes):**

1. Read the daily email's health lines: "Watched the market X of 24 h" (no such line means all 24 h), "Health: N
   internet outage(s)", the Telegram line, any "KILL SWITCH" line, "update(s) available". Skip the trading numbers.
2. Send `/today` on Telegram once (or `memebot today` at the PC): one screen with what to do today and its command,
   doctor's FIX lines, the next test and the bot's health, never a result. An answer means the PC and the bot are up.
3. Read any alert and act on it (table below).

**What's normal:** no buys 00:00-06:00 UTC (the night skip). Most days end a little down; a few coins make the week.
Paper ignores the kill switch and the daily limit, so those messages in paper only say what real money would do.

**Every week (10 minutes):**

1. `memebot doctor --net`: no FIX lines, "newest backup" under 50 h old, "last BOOST trigger" minutes ago, not hours.
2. Send Claude the doctor output (section 1, step 7).
3. Copy the backup files to a USB stick (section 5).
4. Look at the calendar in section 3: is a test due?

**Alerts (Telegram and email):**

| Message starts with | What it means | What to do |
|---|---|---|
| "pump.fun's BOOST buyback looks different on-chain" | The buyback changed: SOL per coin, number of buys, timing, signer or the share of coins boosted. The bot reads it from the chain ~10 min after graduations | Paper: nothing, keep running; forward the message to Claude. Real money: `/pause` if SOL per coin fell by a quarter or more, the last buy now comes before ~306 s, or fewer coins are boosted (research/BOOST_MONITOR_OCT26.md, section 7) |
| "pump.fun's BOOST buyback is back inside its usual range" | It recovered | Nothing. Real money: `/resume` only after Claude agrees |
| "pump.fun changed PumpSwap's settings: boost_enabled True -> False" | pump.fun switched BOOST off on-chain | Nothing. BOOST buys pause by themselves and resume when it's back on. Any other settings change: tell Claude |
| "pump.fun redeployed" | One of pump.fun's programs was upgraded | Paper: tell Claude. Real money: `/pause`, then re-run section 6's home steps 4-5 |
| "KILL SWITCH: drawdown X% from peak" | Equity fell 25-30% from its peak | Paper: normal for this strategy, it keeps trading; `memebot reset-kill-switch` clears the message. Real money: trading stopped; don't reset until you and Claude have a written reason |
| "Daily loss limit hit" | The day lost 8-10% | Paper: nothing. Real money: buys wait for the next UTC day by themselves; 3 in 7 days pause 3 more days |
| "No BOOST triggers for X h" | The scanner sees no coins (a stall) | `memebot net-check`. Cloudflare block: next row. Everything reachable: `memebot restart` |
| net-check: "BLOCKED by Cloudflare's browser check" | pump.fun's board refuses your connection | `memebot chain-scan`; if the feed works, `memebot set strategies.boost.scan_source=fallback` and `memebot restart`. This starts a new certification test at the next 00:00 UTC: tell Claude first |
| "BOOST scanner: pump.fun refused N scans in a row" | Rate-limited, usually by a VPN | Turn the VPN off at home |
| healthchecks.io "DOWN" | The pings stopped: the PC, the internet or the bot is off | `/status`. No answer: someone at home restarts the PC or double-clicks `start-memebot.bat` |
| "Internet connection lost" / "Back online" | The connection dropped and came back | Nothing |
| The email about Telegram commands | Its line says why | "Another program is reading this bot's messages" means a second bot runs (the laptop?): stop it. "Token was rejected": section 1, step 5 |

**RPC budget:** the bot has no RPC-budget alert. With a HELIUS_API_KEY in .env, its RPC reads go through Helius
(free plan: about 1M calls a month), and so would the chain feed's websocket if you turn the fallback on (~0.3 GB a
day). Check the usage page in Helius's dashboard weekly. To keep the feed on the free public node instead:
`memebot set api.ws_rpc_url=wss://api.mainnet-beta.solana.com`.

---

## 3. The tests' calendar

**The rule: don't open reports or exports with results before the tests read.** Each test below was written down,
with its pass mark, before its data existed. Its answer means something only if nobody who can change the rules (you,
Claude, an outside reviewer) saw the results inside its window first. After seeing a good or bad stretch, it is very
hard not to react: change a setting, stop early, ask for another cut. Each of those turns a fair test into a look at
noise, and BOOST's results are mostly noise week to week (about one buy in 13 makes the money). A look can't be
undone: it goes on research/EXPOSURE_LOG.md and weakens the verdict. Waiting costs nothing: the bot records everything.

What counts as "results": `memebot report`, `share`, `live-check`, `size-check`, `feature-report`,
`graduation-model`, `backtest-boost`; every export (`export-shadow`, `export-graduates`, `tax-export --include-paper`,
the CSV `/research entities` writes); the dashboard; Telegram `/report` and `/scorecard`; the laptop's journal. Some
numbers reach you anyway (`/status`, the daily email, the weekly "BOOST research" message): don't study them, don't
act on them, don't forward them.

| Earliest read | Test | The one command | It decides |
|---|---|---|---|
| Every day, by itself | Certification: a new test from the first 00:00 UTC after the PC's update. GO needs the last 28 days settled, 20 with buys, their mean a buy at least half the test's | Nothing to run. GO is possible 28+ days in; expect none before January | Whether real money is even considered |
| ~Nov 1 (E: a week or more after the update) | T, M and E: a thin crowd, the riskiest fifth, wallet clusters (Ideas #320, #323, #327) | `/research entities` | An entry filter, if one passes |
| ~Nov 7 | Night trading (#285) | `/research night` | Keep the night skip, or turn it off |
| Nov 14 | Slow market (#157), the forward check | `/research paceconfirm` | The slow-market skip |
| ~Nov 20 | A third BOOST slot (#344) | `/research slots` | 2 or 3 slots |
| ~5 weeks after the update | Buy level: 85% against 87.5% and 90% (#347) | `/research levels` | The buy level |
| Now (when you're at the PC or on Telegram) | V: does skipping the busiest coins pay? (#397) | `/research busy` | A skip line for busy coins, if it passes |
| ~Nov 26 (nothing to run: a cloud task reads it) | FP: does riding a farmed coin pay? Paper only (#395) | none | A lead for a separate test, if it passes |
| ~early-mid December | W: does the last few days' jackpot pattern pay over the next two? Also your Mon-Wed -> Thu-Fri version (#390) | `/research pattern` | A shadow skip line, if it passes |
| ~5-6 weeks after the update | Park the give-ups (#351) | `python research/graduates_test.py` | Keep give-ups 24 h, or sell at 2 h |
| When Claude freezes it, then 14 days | Cost audit (#341) | Daily, after 04:00 UTC: `python research/cost_audit.py --collect`. Once, 4 h after the window ends: `python research/cost_audit.py` | The scorer's costs |
| From Nov 2, optional | Stablecoin watcher (F2) | `python research/beyond_recorder.py --stables --hours 24`, started again each day | Read in 2027 |

- The dates assume the PC ran every day. Each day it was off pushes a test later. P's window is fixed (Oct 17 -
  Nov 13), so with the outage it may read "NOT ENOUGH DAYS: the skip stays off". That is a valid answer.
- Running a test early is harmless. It prints counts and INSUFFICIENT, NOT YET or NOT READ YET, and keeps nothing.
  Its first real verdict is saved next to the journal; later runs repeat it.
- `/research` runs the test on the PC and sends you its output. At the PC, the same scripts run with python, e.g.
  `python research/night_test.py`.
- After a test reads, send Claude what it printed. Change a trading setting only when a verdict says so (e.g.
  `/switch slowmarket on` only on "HOLDS: a slow-hours skip may be proposed"). A changed setting starts a new
  certification test (a third slot doesn't).
- `/research entities` writes `research/shadow_<date>.csv`. Don't open it, send it or commit it.
- The cost audit needs a private RPC (HELIUS_API_KEY in .env; it refuses the public one). The give-up test reads the
  RPC in config.yaml. Before the freeze, Claude may ask you for `python research/cost_audit.py --smoke 2026-10-25`
  (a past day: a check of the decoders).

---

## 4. Updating safely

1. Update only when Claude says a version is ready and gives you its hash.
2. At the PC, run `memebot update` (or double-click `scripts\windows\update-memebot.bat`, which runs it). It lists the
   commits, the files, the branch and the hash it would install ("up to ...").
3. Compare that hash with Claude's. Same: type `yes`. Different, or commits nobody told you about: type anything else
   (nothing changes) and tell Claude. Someone else may have pushed.
4. If it shows a `pyproject.toml` diff and asks you to type `install`, do so only if Claude said this version adds
   libraries.
5. It installs exactly that version and restarts the bot. It refuses by itself ("Not installing") if the update would
   overwrite your `.env`, `config.yaml` or journal. Tell Claude if that happens.

From the phone: `/update` lists the same, `/update <hash>` installs it (needs `notify.telegram_allow_update: true`
and the bot under `memebot supervise`). A version that changes libraries or start-up scripts must be installed at
the PC. Once a wallet key is on the PC, add the word live: `/update <hash> live`.

**Never** run a plain `git pull`: it skips every check. Never install a hash from anywhere but Claude's own message.

**Recommended: a branch only you can move** (research/SECURITY_OCT26.md, "What you should do"). Today the PC installs
from `claude/eager-volta-xefnr7`, which every Claude session can push to, and code on the PC can read the wallet key.

1. On GitHub, create a `release` branch and protect it (Settings > Branches): a pull request with your approval
   (a CODEOWNERS file naming you), no force pushes, no deletions, "do not allow bypassing".
2. When Claude says a version is ready, merge its pull request yourself in the GitHub app.
3. On the PC, once, with Claude's help: `git checkout -B release origin/release`. From then on, `memebot update`
   offers only what you merged.

Also: GitHub two-factor sign-in (a passkey), a read-only GitHub credential on the PC, Telegram two-step verification
(Settings > Privacy and Security). With real money: `memebot set notify.telegram_allow_update=false` and update only
at the PC.

---

## 5. Moving or backing up the journal

**The files** (in the `data` folder):

- `memebot.db`, the journal, and `memebot.db-wal`, its newest writes. Since Oct 26 the journal runs in WAL mode: the
  `-wal` file is there while the bot runs and after a hard stop. The two always go together; the `.db` alone misses
  the newest writes.
- `certify_tests.json` and `certify_tests.json.bak`: the certification's record of every test this journal ran.
  They belong to this journal only.
- The tests' verdict files (`*_verdict.json` and their logs).
- `backups\`: a complete copy of the journal every night (the last 7). Each one works on its own.

**Weekly backup (the bot keeps running):** copy the newest file in `data\backups`, `certify_tests.json`,
`certify_tests.json.bak` and the verdict files to a USB stick. Don't copy `memebot.db` itself while the bot runs.

**Moving the whole record to a computer with no journal** (a new PC):

1. Stop the bot (and `memebot dashboard`). Wait for "memebot stopped".
2. Copy the whole `data` folder and `config.yaml`. Not `.venv` (it only works on the computer that made it). Not
   `.env`: type the keys in by hand on the new computer.
3. On the new computer: install (Commands.txt, section A), put `data` and `config.yaml` in the ClaudeBot folder,
   run `memebot status`, then start the bot.

**Two journals (the laptop's from the outage):**

- Keep the laptop's journal apart. Leave it on the laptop, or (with its bot stopped) copy its whole `data` folder
  to a separate folder on the PC, e.g. `%USERPROFILE%\laptop-data`. Never into the PC's `data` folder.
- Never copy one computer's `certify_tests.json` to the other. Each records its own tests. A mismatch stops the
  certification ("isn't the lifetime record's test").
- The tests read the PC's journal only. Don't open the laptop's (`memebot report --db ...` would) before they read.

**Restoring after damage:** stop the bot and tell Claude first. An older copy of the journal can stop the
certification test.

---

## 6. Before real money

Not yet. Real money needs every box below, then your own decision. A GO never turns money on by itself.

**The evidence**

- [ ] The certification in `memebot report` says GO (the 28-day rule). Expect none before January.
- [ ] `memebot live-check` says GO: 200+ shadow trades over 14+ days above 0 by more than luck, paper within 3
      points of the shadow book, the BOOST switch mostly ON (research/LIVE_READINESS.md).
- [ ] The cost audit has been frozen, collected for 14 days and read, and Claude has set the scorer's costs from it
      (research/STATUS.md, "Still to do before money").
- [ ] The tests in section 3 have read.

**Running it from home**

- [ ] 7 days in a row under `memebot supervise` with no unplanned stop (no healthchecks.io alerts).
- [ ] From your phone: `/status`, `/pause` and `/sellall yes` all answer.

**You**

- [ ] Only money you can afford to lose completely. If you're under 18, a parent or guardian is in on it.

**The home steps, the week you go live** (research/LIVE_PATH_OCT26.md):

1. Install the version with `memebot update`, then run its test:
   ```
   python -m pytest -q -p no:cacheprovider tests/test_live_path_oct26.py
   ```
2. `memebot net-check`: pump.fun's frontend-api-v3 and swap-api must answer.
3. The Oct 19 alert was found (section 1, step 6).
4. `memebot live-check --swap`: a buy and a sale built and simulated on live coins, nothing sent. Both must pass.
5. The fork rehearsals (no real money; a HELIUS_API_KEY in .env avoids rate limits). Re-run them after every "pump.fun
   redeployed" alert.
   ```
   python research/live_rehearsal.py pool --size 0.05
   python research/live_rehearsal.py curve --size 0.05
   python research/live_rehearsal.py lifecycle --n 3 --size 0.05
   ```
6. A fresh wallet holding only the stake, its key outside the ClaudeBot folder (research/SECURITY.md, step 5):
   ```
   memebot wallet new --path %LOCALAPPDATA%\memebot\wallet.keypair.json
   ```
   Back the file up offline. Put the line it prints (`MEMEBOT_WALLET_KEYPAIR_PATH=...`) and
   `MEMEBOT_I_UNDERSTAND_THE_RISKS=yes` in `.env`. No other wallets, seed phrases or exchange logins on the PC.
7. Settings: `execution.verify_rpc_url` set to a second RPC from another provider; `execution.router: build` (the
   default); `memebot set notify.telegram_allow_update=false`.
8. Stop the bot, then `memebot new-journal --name paper`: real money starts on a fresh journal (the paper one is kept).
9. In `config.yaml`: `mode: live` and the first stage's settings below. Start the bot (`start-memebot.bat` or the
   autostart), then `memebot status`.

**The first live stage is an execution check, not a profit test.** Claude freezes its rules with you before the first
order (research/STATUS.md, section 3):

- 0.05 SOL a buy, fixed. One open position (`risk.max_open_positions: 1`). No compounding.
- Stop after 100 round trips or 14 days. Review with Claude after the first 10.
- Pause for the day at 0.10 SOL lost. End at 0.25 SOL lost, or 0.25 SOL down from the peak (open stakes count as lost;
  fees and failures included). With these limits the stage ends early about half the time even if the edge is real.
  That says nothing about the edge. To reach 100 round trips most of the time, the end would have to be ~0.5 SOL.
  Your choice, before the first order (research/TAILS_OCT26.md).
- Pause on any unexplained balance or position mismatch, a duplicate or unexpected transaction, an unknown outcome,
  a program change, a confirmed sandwich, or slow landings (one over 20 s, or 2 of the last 10 over 10 s).
- It measures landing times and failures. It can't show the edge either way: a profit proves nothing.
- After any pause, nothing loosens by itself. It resumes only with a written diagnosis and your approval.

**After the stage, only on a GO** (research/TAILS_OCT26.md, section 4):

- 0.05 SOL fixed stakes on a 5-10 SOL bankroll (0.5-1% a buy). 0.1 SOL stakes only from 10 SOL.
- Kill switch at 25%. The daily limit and weekly pause as built. Money manager off, no compounding, until 60+ live
  days. Claude sets the exact size values (`risk.*`) with you for your bankroll.
  ```
  memebot set risk.max_drawdown_pct=25 money_manager.enabled=false
  ```
- Expect, at +3-4% a buy: about 0.065-0.095 SOL a day, a losing month one time in six to nine, a worst fortnight
  around -1 SOL, the kill switch in about 1 month in 10.

**How to stop:** from the phone, `/pause` (no new buys), `/sellall yes` (sell everything), `/killswitch` (stop all
trading). At the PC: `mode: paper` in config.yaml, then `memebot restart`.

---

## 7. Taxes (Canada)

This starts with the first real trade. The export counts real trades only.

**What to keep, from the first real trade, for six years:**

1. The journal and its nightly backups.
2. Each year's `memebot tax-export` output.
3. The wallet's history from a block explorer (e.g. Solscan), exported each year.
4. Exchange statements for the SOL you bought and sent to the bot (its cost in CAD), and any SOL or USDC you take out.
5. Receipts: RPC or API subscriptions, the computer's share, the accountant's fee.

**Each January:**

```
memebot tax-export --year 2026
```

It writes a ledger in CAD (one row per acquisition and disposal), a summary and a Koinly CSV to `tax_2026`. Add
`--sol-cost <CAD per SOL>` for SOL you deposited, `--method capital` for a comparison, `--tz America/Toronto` (or
your zone) if the PC's clock isn't on your local time.

**Then see a Canadian accountant.** Bring the summary, the ledger, the explorer export, the wallet's public address
and research/TAX_CANADA_OCT26.md. Its section 5 lists the questions only they can settle: business or capital, the
inventory method, GST/HST, the year boundary. The research says business income is likely. That is not tax advice.

---

## 8. Troubleshooting

| Problem | Fix |
|---|---|
| "memebot is not recognized" | `cd %USERPROFILE%\ClaudeBot`, then `.venv\Scripts\activate` |
| "No module named 'memebot'" | Stop the bot, then `pip install -e ".[all,dev]"`. Meanwhile `python -m memebot ...` works from the ClaudeBot folder |
| "another memebot is already running" | It already runs (autostart or another window). Don't start a second one |
| Telegram doesn't answer | Is the laptop's bot still running? Stop it. Then check `memebot doctor`'s Telegram lines; if needed, section 1, step 5 |
| "No BOOST triggers for N h" | `memebot net-check`. A Cloudflare block: `memebot chain-scan`, then the fallback (section 2) |
| "SSLV3_ALERT_HANDSHAKE_FAILURE" or "A web filter is blocking" | A VPN or web filter. At home, turn the VPN off. `memebot net-check` lists what's blocked |
| `memebot update` says "Not installing" or "files of the bot were edited on this PC" | Nothing changed. Send Claude the message (`git status` shows edited files) |
| doctor: FIX "certification: ... lifetime record" | Usually a `certify_tests.json` or journal copied from elsewhere. Don't edit the file; tell Claude |
| "No Python at ..." or "Unable to create process" | The `.venv` came from another computer: `rmdir /s /q .venv`, `python -m venv .venv`, `.venv\Scripts\activate`, `pip install -e ".[all,dev]"` |
| The PC doesn't come back after a power cut or a Windows Update restart | Autostart with `-AtStartup` (Commands.txt, section A); BIOS "Restore on AC power loss" = Power On; Windows Update active hours over the night |
| "KILL SWITCH" in paper | Normal: paper keeps trading. `memebot reset-kill-switch` clears the message |

Logs: `notepad logs\memebot.log`. For anything else, send Claude the doctor output (section 1, step 7).
