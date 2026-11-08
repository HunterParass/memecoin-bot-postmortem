# `memebot today`: the owner's one screen (Nov 8)

## In plain English

- Built and tested: `memebot today` at the PC, `/today` on Telegram. One screen, never more than 15 lines.
- It says, in this order: what to do today with the exact command; what doctor marks FIX; which registered test
  reads next and when (counts, never results); the bot's health in two lines.
- Mechanism only. It reuses doctor's checks and the tests' own counting rules; it never touches a result, a return,
  a win rate or P&L, and a test proves that (every result reader of the shadow book is a trap while it runs).
- Speed: the calendar takes 0.1 s on a 2,700-trade journal (VERIFIED); doctor's own git fetch and Telegram check
  add a few seconds, as they do for `memebot doctor`.
- What to do: `memebot update` to the version with it, then send `/today` each morning instead of reading doctor.
  Send Claude `memebot doctor --net` once a week as before (the screen says so on Mondays).
- 14 tests pass (tests/test_today_screen.py); ruff clean. Nothing registered changed; no blinding exposure.

## What the screen shows

```
memebot today  Sun Nov 08, 05:24 UTC  paper  code b68236d
DO NOW (1)
  1. /research night  <- the night test can read (21 of 20 qualifying nights); send Claude what it prints
BROKEN (4 FIX lines; memebot doctor has the detail)
  - HEARTBEAT_URL: not set (healthchecks.io tells you if the PC or the bot goes silent: the one alarm that wo…
  +3 more
NEXT TESTS (run one only when READY; never open results before a test reads)
  night       READY    now                -> /research night  (21 of 20 qualifying nights)
  paceconfirm NOT YET  Nov 14 06:00 UTC   -> /research paceconfirm  (fixed window Oct 17 - Nov 13)
  entities    NOT YET  ~Nov 16            -> /research entities  (T, M 873 of 1,200 buys; E ~0 of 800 snapsho…
  later: slots Nov 20 06:00 UTC | levels ~Dec 20 | graduates ~Dec 28 | crowd after entities
health: bot alive 2 min ago | trigger 64 min ago | errors 24 h: none
        unscored 7 h+: 0 | tapes 369 of 369
```

This sample ran on a SYNTHETIC journal built here (2,662 made-up triggers Oct 17 - Nov 8, a third of them rule
buys, all placeholder results), not the PC's. The PC's screen will differ in every number. 13 lines; the worst case
(a silent bot, a stall, updates, five READY tests, ten FIX lines, a Monday) is 15 lines (tested).

**DO NOW** (the exact command, most urgent first):

| When | Line |
|---|---|
| `last_alive` older than 10 min (the bot writes it every minute) | `memebot restart  (or double-click start-memebot.bat)` |
| doctor: no BOOST trigger for 2 h+ | `memebot net-check  (all reachable: memebot restart)` |
| doctor: updates available | `memebot update` |
| a registered test is READY | its one command (`/research night`, `python research/graduates_test.py`, ...) |
| Monday (UTC) | `memebot doctor --net`: send its output to Claude, copy data\backups to the USB stick |

Over three items: the first two plus "+N more: the READY tests below; memebot doctor for the rest".

**BROKEN**: doctor's FIX lines, the first one or two in full (cut at 110 characters), then "+N more". Doctor itself
is unchanged on the screen; its checks now come from one function (`doctor_checks`) that both commands read.

**NEXT TESTS**: the three soonest unread tests, each with its state, when, command and a count; the rest on one
"later:" line when it fits; a test with its verdict kept reads READ and sorts last. States: READY (its bar is met:
run it), NOT YET (a count or a date), ON HOLD (entities, until ~90% of the rule's buys since Oct 30 have their tape,
STATUS item 6), LATER (crowd, until T and M read), READ.

**health**: bot alive, last trigger, backup age, RPC on course X of Y, errors in 24 h; certification test number and
days written, buyback SOL / buys / last buy's time, shadow trades unscored 7 h+, tapes since Oct 30. All taken from
doctor's own lines by prefix; a line doctor doesn't print is left out.

## How the calendar counts (mechanism only; the scripts stay the authority)

| Test | What `today` counts | Bar | Date shown |
|---|---|---|---|
| night (#285) | UTC days from Oct 17 with 3+ rule buys at 00-06 and 3+ in the rest, window ending 6 h before the newest trade | 20 | from the last 14 days' pace of qualifying nights |
| paceconfirm (#157) | nothing: a fixed window | - | Nov 14 06:00 UTC |
| slots (#344) | days from Oct 23 with the scanner up 12 h+ ("up" records) | 20, and not before Nov 20 06:00 | fixed, or the day the 20th counting day lands |
| entities (T, M #323 #327; E #320) | rule buys after Oct 16 22:18 to 8 h before the newest; E snapshots of method 3, timed, read within 10 s, funders 50%+ (about) | 1,200; 800 | from the last 7 days' pace; ON HOLD under ~90% tapes |
| levels (#347) | from the first midnight after the first trigger stamped with both levels: counting days (12 h+ up) and daytime triggers (not 00-06) | 28 days and 6,000 | the later of the two paces |
| graduates (#351) | rule buys (strict rule check) from Oct 28, closed, not graduated while held, 2 d 2 h settled | 400 | from the last 7 days' pace |
| crowd (#368) | nothing until T and M read | 1,200 or 60 days | "after entities" |

The counts repeat each script's population in plain Python (no script is imported: they load data files on
import). They can differ from a script's own count by its finer rules (the night test drops buys without a result
and small climbs; the give-up test drops days the scanner covered under 90%; E's "that count" has more
conditions), so a READY here can still print INSUFFICIENT there: running a test early is harmless and records
nothing (RUNBOOK section 3). `test_the_windows_and_bars_match_the_scripts` reads every constant (dates, bars,
settle times, record file names) from the scripts' text, so a change there fails this test instead of going stale.
The certification and the cost audit aren't in the calendar: nothing to run (the first), not frozen (the second).

## What it will never show

No result, return, win rate, P&L, graduation share of the rule's coins, or the hidden tests' own numbers. The one
test that proves it: `test_today_text_reads_no_result_and_the_cli_runs` replaces `ShadowBook.result`, `scorecard`,
`stats`, `scorecard_sets`, `gate` and `weekly_research` with traps, builds the whole screen from a journal and
checks the text for result-shaped words. The screen's own text never formats a percentage. Telegram's reply goes
through `_safe` (the token, .env secrets and the chat id redacted), the same as /status.

## Files

- `memebot/today.py` (new): the screen, the calendar, the actions.
- `memebot/cli.py`: `cmd_doctor` split into `doctor_checks(args)` (the list) and the printing; `today` subcommand
  (`--db` as doctor). Doctor's output is unchanged (test_doctor_still_prints_its_sections, and test_boost's doctor
  test still passes).
- `memebot/notify/telegram_bot.py`: `/today` (runs the builder off the event loop with `asyncio.to_thread`: doctor's
  git fetch and Telegram check take seconds), in HELP and the docstring.
- `docs/RUNBOOK.md` section 2: the daily step now says `/today`.
- `tests/test_today_screen.py`: 14 tests (constants against the scripts; night, slots, entities, give-ups counts; a
  kept verdict; the 15-line worst case; the actions' commands; no result read + the CLI; doctor's sections; the
  Telegram reply; the pace estimate).

Run: `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_today_screen.py tests/test_telegram_health_oct20.py
tests/test_telegram_security.py "tests/test_boost.py::test_new_journal_keeps_the_old_one_and_doctor_runs"` (34 pass);
`ruff check --select E,F,W,I --line-length 120` clean on the four files.

## Limits (honest)

- The ETAs ("~Nov 16") are the current pace extended; a day the PC is off moves them. The fixed dates (Nov 14,
  Nov 20) are the scripts' own.
- `/today` runs doctor's checks inside the bot's process, in a thread, on a second SQLite connection: the same
  thing `memebot doctor` does today while the bot runs. Unverified on the PC until it runs there; the Telegram
  path is tested with a fake API only.
- The weekly reminder is on Monday UTC, not the owner's local Monday morning.
- Doctor's long FIX lines are cut at 110 characters; `memebot doctor` has them in full.

## What I'd build next

1. One Telegram message a day at a fixed hour with this screen (the daily email already goes; the owner reads the
   phone), with the owner's yes.
2. A `memebot today --all` for the full action list when more than three are due (today it points at doctor and the
   READY tests).
3. Once a test reads: the screen could say "verdict kept on <date>: send Claude logs/research/<file>" from the
   record's own timestamp instead of "send Claude its printout if you haven't".
