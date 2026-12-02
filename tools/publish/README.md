# Publishing this project

Three tools, used in this order. Nothing here pushes or uploads anything by itself.

| Tool | Runs where | What it does |
|---|---|---|
| `scrub.py` | the cloud session (or any machine with the repository's URL) | Makes a scrubbed copy of the whole history: every commit under the owner's account, private paths removed, private text replaced. |
| `verify.py` | same | Checks the scrubbed copy's every blob, commit message and author; prints counts and paths only. |
| `export_db.py` | the home PC | Makes a cleaned, shareable copy of the bot's journal (the pump.fun data). |

## What the scrub changes (the defaults)

- **Authors:** every commit's author and committer become the owner, with the GitHub no-reply address (GitHub
  Settings > Emails, "Keep my email address private": it looks like `12345678+username@users.noreply.github.com`).
  So the commits count on the owner's profile and no private address is published. The Co-Authored-By lines stay.
- **Removed from every commit:** `SecondBrain/` (the private notes vault, which includes an owner profile) and the
  short-answer skill folder in `.claude/skills/`.
- **Replaced in every text file and commit message:**
  - a Windows user folder name becomes `you` (one test);
  - a private-network example address becomes `100.64.12.34` (two tests);
  - a health term in the project notes becomes "short-answer", unless `--keep-health-notes` (the owner chose to
    keep it on Dec 2, so the published copy uses `--keep-health-notes` and `verify.py --allow-health-notes`).
- **Kept as is:** everything else, including `ideas.md`, `Ideas.txt`, the research folders, `research/EXPOSURE_LOG.md`
  and the farm-test and A1 records.
- **Never in the repository:** `.env` (no commit ever held it) and the journal (`data/`, ignored).
- **Expected verify notes:** the secret-leak tests feed the redactor fake keys on purpose (`tests/test_secret_leaks.py`
  and two others). `verify.py` allows them there only when they look fake. If GitHub's push protection still flags
  one when pushing, it's one of these fakes: mark it as "used in tests".

## Publishing the repository

Published Dec 2, 2026: https://github.com/HunterParass/memecoin-bot-postmortem (`main` only). To refresh it, rerun
step 3 below: `push --mirror` replaces the public copy with a new scrub of the private repository.

1. On GitHub, create a **new, empty, public** repository (no README, no licence, no .gitignore).
   - Don't make the existing private repository public: its old, unscrubbed commits could stay reachable there.
2. Copy your no-reply address from GitHub Settings > Emails.
3. Send the session three things: the new repository's name, the no-reply address, and the licence you want (MIT is
   the usual choice for code; the data uses CC BY 4.0). The session then runs:

   ```
   pip install git-filter-repo
   python3 tools/publish/scrub.py --source <private repo URL> --out <folder> --name "Your Name" --email <no-reply> \
       --keep-health-notes --only-main        # the Dec 2 choices
   python3 tools/publish/verify.py <folder>/repo.git --owner-email <no-reply> --allow-health-notes
   git -C <folder>/repo.git push <public repo URL> main:main     # (a --mirror push also deletes refs; the cloud
                                                                  # session's git proxy refuses deletions)
   ```

   It only pushes after `verify.py` prints CLEAN.
4. The private repository stays as it is: the bot on the PC keeps updating from it, and the monthly forward-test job
   keeps committing there.

## Publishing the pump.fun data from the home PC

1. `/update` the bot first (Telegram), so this folder is on the PC.
2. On the PC, in the bot's folder (PowerShell):

   ```
   .venv\Scripts\python tools\publish\export_db.py
   ```

   - It writes `public_export\` and `public_export.zip`: the journal minus private tables, cleaned text, a
     MANIFEST.json and a DATA_README.md (the dataset card).
   - By default it keeps only rows from before Oct 17, 2026. The later rows are the answer sheet for the locked
     tests (certification test 3; the flow test, read from Jan 30, 2027). After those reads, run it again with
     `--all --out public_export_all`.
   - The bot can keep running; stopping it first is tidier.
3. Upload:
   - **Under 2 GB:** on the new public repository, open Releases, choose "Draft a new release", attach
     `public_export.zip`, and publish.
   - **Over 2 GB:** create a free Hugging Face account, choose New Dataset (public, licence CC BY 4.0), and upload
     `public_export.zip` and `DATA_README.md` (as the dataset's README) in the browser.
4. Put the link in `README.md` and `FINAL_VERDICT.md` ("The data").
