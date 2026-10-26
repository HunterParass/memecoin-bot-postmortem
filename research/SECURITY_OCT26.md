# Who can steer the bot from outside? (security review, Oct 26 2026: remote control and the update path)

**Short answer.** Nobody outside can command the bot or reach the wallet through Telegram, the dashboard, a coin's
name or the Claude review: those were attacked here and hold. **The weak point is the update path.** Any code
that runs on the PC can read the wallet key, in paper mode as much as live, and the PC installs whatever is pushed
to `claude/eager-volta-xefnr7`. Every Claude session on this repository can push to that branch, and nothing on the
PC checks who wrote a commit. Three things are fixed in the code:

- The update .bat no longer pulls and pip-installs without showing anything.
- An update can no longer silently overwrite the PC's own `.env` and `config.yaml`. git used to replace them
  without a word whenever a commit carried them, and a key kept only in `.env` would have been gone.
- An update now asks for the extra `live` word whenever a wallet key is on the PC.

The rest comes down to GitHub settings only you can change ("What you should do", below).

Scope: every way to control the bot or feed it instructions: Telegram (all commands), `/update`,
`update-memebot.bat`, the supervisor and autostart, the Claude review, the dashboard, email, logs and settings.
Not repeated here: a malicious API or RPC node (Round 5 in research/REVIEW_OCT15.md) and the signing guard
(research/SECURITY.md). Tests: tests/test_security_oct26.py (fakes only: Telegram and Anthropic are mocks, GitHub is
a local bare repository). The fixed findings' tests fail on 474090a. Each open finding has a strict xfail that
reproduces it today; it turns red once someone fixes it, so the marker comes off with the fix.

## Threat model

What an attacker can gain, worst first: **the wallet's funds** (the key), then **control of trading** (sell
everything at a bad price, stop the bot, change what it buys), then **data** (positions, equity, results).

Three facts set the stakes:

1. **Code that runs as you on the PC can take the key.** `load_dotenv()` puts `MEMEBOT_WALLET_PRIVATE_KEY` or
   `MEMEBOT_WALLET_KEYPAIR_PATH` into the environment of every `memebot` command, in paper mode as in live. A key
   file can be read from disk, wherever it is. Keeping secrets out of git's and pip's environment
   (`version.SECRET_ENV`) stops accidents only. A build script that pip runs from the bot's folder can still open
   `.env`.
2. **So whoever can put new code on the PC can take the wallet.** That means three ways in: `/update` on Telegram,
   `update-memebot.bat` (or `git pull`), and new libraries pip downloads. A malicious commit doesn't even have to
   wait for the restart. The old process keeps running for a moment after the merge, and its in-function imports
   load the new files.
3. **Everything else only sends text.** Telegram commands run a fixed set of actions. The review's answer goes to
   reports/ and to your phone as words. The dashboard only answers GET requests. Email, the heartbeat and logs only
   send.

Who the attacker can be:

| | Attacker | Reaches |
|---|---|---|
| A | An outsider: a coin creator (names, symbols), a stranger on Telegram, someone on your Wi-Fi | Telegram's front door, the review's prompt, the dashboard with `--lan` |
| B | Someone with the bot's Telegram token | Can send messages as the bot and read commands; **cannot** send commands as you |
| C | Someone inside your Telegram account (SIM swap, a stolen session) | Every command, as you |
| D | Someone who can push to the branch the PC follows: your GitHub account, a leaked token, **or a Claude session steered by text it read** (web pages, coin data, API answers) | The code the PC runs next, so the key |
| E | A malicious API or RPC node | Covered in Round 5 |

D is the realistic route to the key. Claude sessions read hostile text all the time (pump.fun pages, forums, coin
metadata, API errors), and every one of them can push to the branch the PC installs from.

## Findings

| # | Severity | Finding | Precondition | Where | Status |
|---|---|---|---|---|---|
| 1 | **HIGH** (funds) | The PC runs whatever is on `claude/eager-volta-xefnr7`, and nothing checks who wrote it. The `/update` listing shows the pusher's own words (author, subject). Claude's commits carry SSH signatures the PC can't verify (no allowed-signers file, so `%G?` shows `N`). Pinning that key wouldn't help either: it proves only that *some* Claude Code session made the commit, and anyone can open one. The listing named no files. In paper mode with a key in `.env`, `/update <hash>` asked for nothing more | D, plus your tap on `/update <hash>` | memebot/notify/telegram_bot.py:585-625, memebot/utils/version.py:105-150 | **Partly fixed**: the listing names the files, the branch, and whether git checks signatures on this PC. With a key on the PC, paper asks for `live` too. The rest needs GitHub settings (below) |
| 2 | **HIGH** (funds) | `update-memebot.bat` ran `git pull --ff-only`: whatever the branch held at that second, unseen, with no question asked. When pyproject.toml changed, it ran `pip install -e .[all]` unattended. Libraries aren't pinned, so pip took whatever PyPI held that day, and their install scripts ran on the PC | D (or a poisoned library on PyPI), plus a double-click | scripts/windows/update-memebot.bat (old lines 7-22) | **Fixed**: the .bat runs `memebot update` (memebot/cli.py:997-1043). It shows the commits, files, branch and signature status. It installs exactly the commit it showed once you type `yes`; a push made while you read never gets in. pip runs only after a second answer, `install`, typed with the pyproject.toml diff on screen. Both answers come before anything changes. The whole .bat is one parenthesised block, so a new version of the file can't change what runs |
| 3 | **HIGH** (funds) | git silently replaces an *ignored* file when an incoming commit tracks its path. A commit carrying `.env`, `config.yaml` or `data/memebot.db` (a slip, e.g. `git add -f`, or on purpose) overwrote the PC's own, whether through `/update`, the .bat or `git pull`. A key kept only in `.env` would be gone for good. Another chat id and token in `.env` hand the Telegram control to someone else, with no code in the diff. Reproduced with git 2.43 | D, or any slip that commits one of those files, plus the usual tap | memebot/utils/version.py:132-151 | **Fixed**: the plan lists the PC's own files an update would replace ("WOULD OVERWRITE"). `/update` and `memebot update` refuse it. A `git pull` by hand still has no such check: use `memebot update` |
| 4 | MEDIUM (control) | `memebot telegram-setup` saves the newest private message's chat as the owner: anyone's, including a message sent up to 24 h before setup started (Telegram keeps unread updates that long). It prints `Connected to <their first name>`, which they choose | A who knows the bot's @username (a re-run of setup for an existing bot, e.g. to fix a wrong chat id) | memebot/notify/telegram_setup.py:39-47, 65-80 | Open. Fix: a one-time code. Show `https://t.me/<bot>?start=<code>` on the PC, and accept only a private, unforwarded `/start <code>` sent after setup began |
| 5 | MEDIUM (control; some funds) | A hijacked Telegram account has every command. The confirmation words (`yes`, `live`, the hash) are printed by the bot, so they stop slips, not attackers. `/sellall yes` sells at the emergency slippage (25%, engine.py:2681 via 3401): an attacker who also runs a sandwich bot can take up to that much of the open positions. `/update <hash> live` installs whatever is on the branch (not attacker code unless D too). `/killswitch` and `/pause` stop trading. `/review` has no rate limit, so each call costs Anthropic credit | C | memebot/notify/telegram_bot.py:381-464 | **Fixed** (after the review, below): once you run `memebot totp-setup`, `/update`, `/sellall`, `/switch` and `/restart` need your authenticator app's 6-digit code, each code works once, and 5 wrong codes lock them for 10 minutes. `/sell` and `/sellall` start at the normal sale slippage and widen only after a failure. Still yours to do: Telegram two-step verification (`/killswitch`, `/pause` and `/review` need no code) |
| 6 | LOW (data, phishing) | A leaked bot token lets someone write to you *as the bot*: a fake alert, a fake "Claude review: send /update ... live", "move your funds". It also lets them read your commands by racing `getUpdates`. They can't send commands: updates come only from Telegram, signed in as you | B | `.env`, `TELEGRAM_BOT_TOKEN` | Owner: never paste `.env` anywhere. If the token leaks, BotFather `/revoke`, then `memebot telegram-setup` |
| 7 | LOW (control, through you) | Prompt injection into the Claude review. Outside text reaches the prompt verbatim: closed trades' symbols (review.py:128), skip reasons (143, which can carry API error text), rejection reasons (141, 168). The answer is **text only**. It goes to Telegram, email, the dashboard and reports/ (cli.py:376, review.py:296-299), and nothing applies it (test). The risk is you applying a planted proposal by hand, e.g. `api.rpc_url` or a slippage limit. The channel is small: a legacy pump.fun mint's symbol is at most 10 bytes on chain, but our code doesn't cap it, and newlines pass | A (a coin the bot trades or records), or E for the error text | memebot/review.py:117-219, 92-101 | Open. Fix: strip control characters and cap symbols at 16 characters in `build_context`. Tell the model the journal's strings are data, never instructions. Drop or flag proposals outside the tunable sections (exits, strategies, scoring, the risk numbers), so never `api.*`, `execution.*`, `notify.*`, `safety.*`, `mode` or `storage.*` |
| 8 | LOW | The confirmation hash is 12 hex characters (48 bits of SHA-1). Someone with push access can make a second commit with the same prefix in GPU-hours, and swap it in after you checked the first one on GitHub. It only matters if you read diffs on GitHub, and D can push straight away anyway | D | telegram_bot.py:609 | **Fixed** (after the review): `/update` asks for 16 hex characters (64 bits) |
| 9 | LOW | The library and start-up check is case-sensitive, but Windows isn't. `Scripts/windows/start-memebot.BAT` or `PyProject.toml` lands on the same file and passes as harmless code. It gains nothing beyond finding 1; it only defeats the "install this one at the PC" gate | D | version.py:139 | Open. Fix: compare `f.lower()` |
| 10 | LOW (data) | `memebot dashboard --lan` has no login and plain HTTP: anyone on the Wi-Fi sees positions, equity and settings. Everything else holds: GET only, a strict CSP, the Host check, the journal opened read-only | A on your network | cli.py:2093, dashboard/server.py | **Fixed** (after the review): beyond 127.0.0.1 every request needs a random key, new at each start, in the printed link once and then a cookie. Still plain HTTP, so someone on the same Wi-Fi who watches the traffic can read the key: Tailscale, never `--lan` on shared Wi-Fi |
| 11 | LOW | `/update` sends git's error text to Telegram unredacted ("Couldn't check for updates: ...", "Not updated: ..."). If the PC's remote URL carries a token (`https://<token>@github.com/...`), it would go out | only if the repo was cloned with a token in the URL | telegram_bot.py:592, 623 | Open. Fix: pass both through `self._safe` and strip `//user:pass@` |
| 12 | LOW | `.env` is created with default permissions: 0644 on Linux and macOS. On Windows it inherits the folder's ACL, which is owner-only under `%USERPROFILE%` but readable by all users under `C:\` | another account on the same PC | cli.py:75-100, telegram_setup.py:26-36 | Open. Fix: create it owner-only, as the wallet file already is (icacls on Windows) |

### Checked and holds

- **Who can command the bot**: only the owner's private chat. The chat id and the sender id must both equal
  `TELEGRAM_CHAT_ID`, the chat must be private, and anything with `sender_chat`, `forward_origin`, `forward_date` or
  `via_bot` is refused (telegram_bot.py:220). A group is refused even with the owner in it, and so are anonymous
  admins, channels, forwards and inline bots. Strangers get no reply: no oracle, and the health line says "a
  command was ignored". Edited messages are never requested (`allowed_updates=["message"]`, test).
- **Replay**: a command older than 5 minutes is ignored, and each batch is confirmed to Telegram before it runs, so
  a restart can't run it twice.
- **Argument injection**: none reaches a command line or a file. `/research` runs fixed argv lists (no shell
  anywhere in the code: no `shell=True`, no `os.system`). `/switch` writes only its two keys, with their frozen
  values, validated after the write. `/update` installs the hash git fetched, never the text you typed: your text
  only has to match its prefix. `/sell` matches open positions only.
- **YAML**: `yaml.safe_load` everywhere (config, `memebot set`). `memebot set` validates the whole file before
  writing. Paths such as `db_path` and `log_dir` come only from your own config. No Telegram command sets a path.
- **The Claude review** (`/review` and the nightly run): it sends a digest of the journal plus the strategies,
  exits, risk, safety and scoring settings. It sends no keys, no `.env` value and no wallet address (test with fake
  secrets). It uses no tools. Its JSON answer becomes reports/review-DATE.md and .json, a journal event, the
  dashboard's panel (rendered with `textContent`) and a Telegram/email text. No code reads a proposal back to act
  on it.
- **The daily email**: equity, closed and open trades by symbol, halts, health and the update line. No keys, no
  addresses. Its subject is one line, so no header injection.
- **Logs**: the token, API keys, base58 keys and keypair arrays are redacted, httpx is at WARNING, and tracebacks
  in the file log are redacted. The console's rich tracebacks are drawn from the exception itself, not the redacted
  text: latent only, since no exception found carries a secret (`ApiError` names the path, not the keyed URL).
- **Supervisor and autostart**: the scheduled task runs at Limited level (never elevated). The restart-request file
  and the heartbeat sit in logs/: only something already on the PC can touch them. The instance lock is an OS lock.
- **Webhooks**: the bot serves none. A webhook someone sets on its token is removed (it would block commands).
- **Git itself**: a commit can't change `.git/config`, hooks or the remote. `merge --ff-only` refuses rewritten
  history. It also refuses to overwrite an untracked file that isn't ignored. It does overwrite an ignored one,
  which is finding 3.

## What was fixed (Oct 26)

- `memebot/utils/version.py:17-23`: `wallet_key_on_this_pc()`, a key set up in `.env` whatever the mode.
  version.py:105-127: the listing (`UpdatePlan.text`) names the files (first 12), the branch, whether git checks
  signatures here (`merge.verifySignatures`), and any of the PC's own files the update would overwrite.
  version.py:138-150: the plan reads all three. version.py:153: `file_diff` shows one file's changes.
- `memebot/notify/telegram_bot.py:598-616`: `/update` refuses an update that would overwrite the PC's own files. It
  asks for `live` whenever a key is on the PC, and says why.
- `memebot/cli.py:997-1045`, plus parser line 2593: `memebot update`, the PC's `/update` (above), with the same
  refusal.
- `scripts/windows/update-memebot.bat`: runs `memebot update` inside one parenthesised block. No `git pull`, no
  unattended pip.
- README (remote access, Telegram updates) and Commands.txt (section D): update with `memebot update` or the .bat,
  never a plain `git pull`, which skips the checks. `live` is needed once a key is on the PC.
- Tests: tests/test_security_oct26.py has 8 passing tests and 4 strict xfails (findings 4, 7 twice, 9). Six of the
  passing tests failed on 474090a. On the old code the overwrite test ends with `.env` holding the pushed
  `TELEGRAM_CHAT_ID=666`. Two existing update tests now clear the key variables, so a developer's environment can't
  change their result.

## What you should do (in order of value)

1. **Keep only the stake in the trading wallet** (research/SECURITY.md, item 1). It caps everything above,
   finding 1 included.
2. **Have the PC follow a branch only you can move.** This is the one change that closes finding 1's main route.
   Create `release` on GitHub and protect it (Settings > Branches): require a pull request with one approval from
   you (a CODEOWNERS file naming you), no force pushes, no deletions, and "do not allow bypassing". Claude keeps
   pushing to `claude/...` branches. When Claude says a version is ready, merge its pull request from the GitHub
   app; the merge shows you every file. On the PC, once: `git checkout -B release origin/release` (Claude can walk
   you through it). From then on `/update` and `memebot update` only ever offer what you merged.
3. **GitHub**: two-factor sign-in with a passkey or security key. Check Settings > Sessions and Applications now
   and then. On the PC, use a credential that can only **read** this repository: a read-only deploy key, or a
   fine-grained token with Contents: read. Then code that ever got onto the PC can't push from there to your other
   machines.
4. **Telegram**: Settings > Privacy and Security > Two-Step Verification. Check Active Sessions. Never share the
   bot token. If it leaks, BotFather `/revoke`, then `memebot telegram-setup` (run setup only right after creating
   or revoking the bot, until finding 4 is fixed).
5. **Install only the hash Claude gave you.** Before `/update <hash> live`, check that the hash matches the one in
   Claude's last message in the session that made it. A hash in the bot's listing that no session told you about
   means someone else pushed.
6. **Run `memebot totp-setup` once** (at the PC, with your phone's authenticator app). Then `/update`, `/sellall`,
   `/switch` and `/restart` need the app's code, which someone inside your Telegram account doesn't have. Without
   it, once real money runs, set `notify.telegram_allow_update: false` and update at the PC with
   `scripts\windows\update-memebot.bat` over remote desktop.
7. **Optional, strongest**: sign what you merge, and have the PC check it. Set up an SSH signing key on your laptop
   (`git config gpg.format ssh`) and sign the release merges. On the PC, put your public key in an
   allowed-signers file outside the bot's folder: `git config gpg.ssh.allowedSignersFile <file>` and
   `git config merge.verifySignatures true`. Every update then refuses a newest commit you didn't sign, and the
   listing says "git checks the newest commit's signature".
8. **No other wallets on the bot's PC**: no browser wallet extension, no seed phrase in a file, no exchange login
   saved in the browser. Code that reaches the PC would look there too.
9. **Dashboard**: 127.0.0.1, or Tailscale. Never `--lan` on a network you share (its key travels unencrypted).

## Proposed fixes for the open findings (all done the same day: the two sections below)

- **4**: the pairing code (above). This is the next fix to make: about 15 lines and a test that already exists
  (the xfail).
- **5**: TOTP for the commands that change something (stdlib `hmac`, RFC 6238, a ±1 step window). Telegram-started
  sales begin at the normal sale slippage.
- **7**: the cap and character filter in `build_context`, one sentence in the system prompt, and a proposal
  allowlist in `telegram_text` and `render_markdown`.
- **8, 9, 11**: one line each (16-character prefix, `f.lower()`, `_safe` plus stripping credentials from URLs).
- **10**: a token for non-local dashboard requests.
- **12**: create `.env` owner-only.
- **Libraries**: a lock file with hashes (`pip install --require-hashes -r requirements.lock`) built on the laptop.
  Then a library change installs exactly what was tested, never "whatever PyPI holds today".

## Fixed after the review (Oct 26, the same day)

- **4 (pairing):** `memebot telegram-setup` shows `https://t.me/<bot>?start=<code>` with a new one-time code and pairs
  only with a private, unforwarded `/start <code>` sent from that chat after setup began
  (memebot/notify/telegram_setup.py `chat_from_updates`, `wait_for_chat`).
- **7 (the review's prompt):** symbols are cut to 16 characters and every outside string (symbols, skip and rejection
  reasons) has its control characters taken out; the system prompt says the digest's strings are data, never
  instructions; proposals outside exits, strategies, scoring and risk are not relayed (Telegram) and only their
  setting is named in the report (memebot/review.py `plain`, `tunable`).
- **9:** the library and start-up check compares in any letter case (memebot/utils/version.py).
- **11:** git's error text goes to Telegram through the bot's redaction and with any `user:password@` taken out of
  URLs (memebot/notify/telegram_bot.py `_no_credentials`).
- **12:** `.env` is written owner-only (0600) outside Windows; on Windows it keeps the folder's permissions (keep the
  bot under your user folder).
- Left at first: 5, 8, 10 and the hashed lock file. Done next, below.

## Fixed next (Oct 26): 5, 8, 10 and the libraries

Tests: tests/test_security_oct26_open.py (fakes only: no network, temporary `.env` files, RFC 6238's own test key).

- **5 (a second factor):** `memebot totp-setup` makes a 160-bit secret, shows the `otpauth://` link, a QR code when
  the optional `qrcode` library is installed (`pip install qrcode`; not a dependency), and the key to type in. It
  saves `MEMEBOT_TOTP_SECRET` in `.env` (owner-only) only once the app shows a matching code.
  `memebot totp-setup --disable` removes it. With it set, `/update`, `/sellall`, `/switch` and `/restart` end with
  the code (`/sellall yes 123456`), checked as RFC 6238 says: HMAC-SHA1, 30 s steps, one step either side,
  compared in constant time (memebot/notify/totp.py). A code works once: only a step later than the last one used
  passes, and the journal keeps that step, so a code read off the chat can't be replayed after a restart either.
  Five wrong codes in 10 minutes lock the four commands for 10 minutes, the right code included, and the lock goes
  out by email too. A command without a code is told what to send. The secret is redacted in logs like every key,
  and git and pip never get it. `/sell` and `/sellall` now sell at the normal sale slippage (3%, 15% on the curve,
  10% for a graduated BOOST coin), and widen only after a failure on price, as normal exits do (12% at most for
  two failures, then 25%). The bot's own urgent sales (crash, rug, insider alarm) are unchanged
  (memebot/engine.py `sell_position(urgent=False)`).
- **8:** `/update` asks for 16 hex characters, and the listing and `memebot update` show 16.
- **10:** `memebot dashboard --lan` (or any `--host` that isn't a loopback address) makes a random 128-bit key at
  each start. The printed link carries it once; the page then sets a cookie (HttpOnly) and drops the key from the
  address bar. A request with neither gets 401 (memebot/dashboard/server.py `needs_key`, `same_key`). 127.0.0.1
  is unchanged.
- **Libraries:** requirements.lock pins every library (pyproject.toml's dependencies, its `[all]` extra, and
  setuptools and wheel for installing the bot itself) with the SHA-256 of every file of that version. It is one
  universal lock, made with `uv pip compile pyproject.toml requirements.in --extra all --universal --python-version
  3.11 --generate-hashes -o requirements.lock` (the command is at its top). Checked here: `pip download
  --require-hashes --only-binary :all:` fetched all 38 wheels for Windows CPython 3.11 and 3.12 (win_amd64), and a
  fresh Linux venv on 3.11 and on 3.12 installed from it and imported the bot. When pyproject.toml or the lock
  changes, `memebot update` shows the changes (for the lock: one line per library, and a warning when a version
  keeps its number but gets other files). After your `install`, it runs `pip install --require-hashes
  --only-binary :all: -r requirements.lock`, then `pip install --no-deps --no-build-isolation -e .`, so pip fetches
  nothing that isn't hashed and builds no library from source (memebot/utils/version.py `install_steps`). A
  checkout without the lock installs as before. When a library changes, Claude rebuilds the lock with that command
  and commits both. A test fails when pyproject.toml asks for a library the lock doesn't pin. The update that
  brings the lock changes requirements.lock, so Telegram's `/update` refuses it: install it at the PC with
  `memebot update` (or the .bat), which lists its 38 libraries as new and asks for `install`.
