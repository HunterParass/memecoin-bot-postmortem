@echo off
REM Shows what the newest version of memebot would install (commits, authors, files), installs exactly that
REM version once you type yes, and restarts the bot on it. Double-click it (for example over remote desktop).
REM Open positions are kept; files you edited here are never overwritten. New libraries are installed only after
REM a second answer. The Oct 26 security review: this used to pull whatever the branch held and pip-install new
REM libraries unseen, and that code can read the wallet key.
title memebot update
cd /d "%~dp0..\.."
REM One block: cmd reads a .bat while it runs, and the update may rewrite this very file.
(
    ".venv\Scripts\python.exe" -m memebot update
    echo.
    pause
    exit /b
)
