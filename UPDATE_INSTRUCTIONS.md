# Update instructions: when the home PC is fixed (temporary)

Written Oct 26, 2026. Follow these steps once, in order, the day the PC works again. It takes about 30-45 minutes.
Claude deletes this note after the update. The longer guide is docs/RUNBOOK.md, section 1.

**The version to install:**

```
2f569d8ffeaa1257
```

That is every change up to Oct 26 (rounds 2-4), checked and tested (1,152 tests passed). If Claude pushes more
changes before the PC is fixed, Claude updates this hash. Use the hash written here, not "the newest one".

**When:** start before 6 pm Eastern if you can. The update starts a new certification test at the next 00:00 UTC
(8 pm Eastern until Nov 1, 7 pm after). A setting changed before then is part of that test. A setting changed after
it starts another test.

**You need:** the PC and the laptop, your phone with Telegram, and an authenticator app on your phone (Google
Authenticator or Microsoft Authenticator, free) for step 9.

---

## 1. Stop the laptop's bot

Only one computer may run the bot at a time.

- On the laptop, click the bot's window, press **Ctrl+C**, and wait for "memebot stopped".
- If you installed the autostart on the laptop, remove it. In the ClaudeBot folder, run:
  ```
  powershell -ExecutionPolicy Bypass -File scripts\windows\uninstall-autostart.ps1
  ```
  (If you installed it with `-AtStartup`, use an Administrator PowerShell.)
- Copy nothing from the laptop to the PC: not its data folder, not its config.yaml, not certify_tests.json.

## 2. Turn the PC on and open Command Prompt

Use Command Prompt (not PowerShell), and type:

```
cd %USERPROFILE%\ClaudeBot
.venv\Scripts\activate
```

The prompt now starts with `(.venv)`. Every command below runs in this window.

## 3. Stop the PC's old bot

The old bot may have started by itself. Click its window, press **Ctrl+C**, and wait for "memebot stopped". If it
runs in the background with no window, open an **Administrator PowerShell** and run:
```
Stop-ScheduledTask -TaskName memebot
```

## 4. Download the update (this changes nothing yet)

```
git fetch origin
```

## 5. Safety check

```
git diff --name-only HEAD 2f569d8ffeaa1257 -- .env config.yaml data
```

**This must print nothing.** If it prints a file name, stop here and tell Claude.

## 6. Install the code

```
git merge --ff-only 2f569d8ffeaa1257
```

It lists many files. If it says "Not possible to fast-forward" or "not something we can merge", stop and tell Claude.

## 7. Install the libraries

These are the exact library versions, each file checked against its fingerprint:

```
pip install --require-hashes --only-binary :all: -r requirements.lock
pip install --no-deps --no-build-isolation -e .
```

Both must end without "ERROR". If one fails, stop and send Claude the last few lines. Don't install another way.

## 8. Restart Windows

Start > Power > Restart. The autostart brings the bot back on the new code. If the bot doesn't start by itself,
double-click `scripts\windows\start-memebot.bat` in the ClaudeBot folder.

Then open Command Prompt again and repeat step 2's two lines.

## 9. Set up the phone code (once)

The phone code is a second factor: a hijacked Telegram account can't update or sell without your phone.

```
memebot totp-setup
```

1. It shows a QR code (or a key). Scan it with your authenticator app, or type the key in.
2. Type the 6-digit code the app shows.
3. Then run:

```
memebot restart
```

From now on, `/update`, `/sellall`, `/switch` and `/restart` in Telegram end with the app's current code, e.g.
`/sellall yes 123456`. Each code works once. Five wrong codes lock those commands for 10 minutes.

## 10. Health check

```
memebot doctor --net
```

- OK and NOTE lines are fine. Each **FIX** line needs you or Claude.
- The Network part should end with "Everything the bot uses is reachable."
- If "pump.fun coin board" says **"BLOCKED by Cloudflare's browser check"**:
  1. Run `memebot chain-scan` (10 minutes).
  2. If it says the feed works, run `memebot set strategies.boost.scan_source=fallback`, then `memebot restart`.
     Do this before 00:00 UTC.
- "HEARTBEAT_URL: not set" is a FIX: set up healthchecks.io (README.md, "Get told when the PC is off").

## 11. Telegram

Send `/status` from your phone. If it answers, skip the rest of this step.

If it doesn't answer, or doctor shows a FIX under Telegram:

1. Stop the bot (Ctrl+C in its window).
2. Run `memebot telegram-setup --allow-update`.
3. Open the link it shows on your phone within 3 minutes and press Start.
4. Start the bot again with `scripts\windows\start-memebot.bat`, then send `/status`.

## 12. Check it's up to date

```
memebot update
```

- If it says "The bot is up to date", you're done.
- If the only files it lists are `UPDATE_INSTRUCTIONS.md` and `ideas.md` (notes, no code), type `yes`: that's safe.
- If it lists any other file, answer no and tell Claude.

## 13. Send Claude the doctor output (and only that)

```
memebot doctor --net > doctor.txt
notepad doctor.txt
```

If any line shows an average, a win rate or a % result, delete that line. Then save the file and send it to Claude.

---

## Don'ts until the tests have read (mid-November to December)

- Don't send `memebot report`, `memebot share`, exports (.csv), dashboard pictures or screenshots of results. Send
  only the doctor output.
- Don't run `/research` commands or the test scripts. Each test reads once, on its date. Claude tells you when.
- Don't change settings after the first 00:00 UTC unless Claude says so: each change restarts the certification.
- Don't run the bot on the laptop and the PC at the same time.

## What happens next

Nothing more to do day to day: the bot runs and records. The tests read on these dates (if the PC runs from about
Oct 28):

| When | Test |
|---|---|
| ~Nov 5-7 | Wallet tests (T/M) |
| ~Nov 12 | Night test |
| From Nov 14 | Slow-market test (P) |
| Nov 20 | Third slot |
| ~Nov 28 | Buy level |
| ~Dec 11 | Give-ups |

A GO is possible from about Nov 21 at the earliest. Plan on January.
