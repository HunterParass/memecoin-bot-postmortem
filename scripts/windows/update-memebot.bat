@echo off
REM Download the newest version of memebot and restart it on the new code.
REM Double-click it (for example over remote desktop). Open positions are kept.
REM Only moves forward to the online version: files you edited here are never overwritten.
title memebot update
cd /d "%~dp0..\.."
for /f %%i in ('git rev-parse HEAD') do set OLD=%%i
git pull --ff-only
if errorlevel 1 (
    echo.
    echo git pull failed ^(no internet, or files of the bot were edited on this PC^). Nothing changed.
    pause
    exit /b 1
)
REM Code changes need only a restart. Reinstall only when the list of libraries changed: pip rewriting
REM memebot.exe while the bot runs can break the install ("No module named 'memebot'").
git diff --quiet %OLD% HEAD -- pyproject.toml
if errorlevel 1 (
    echo The bot needs new libraries: installing them...
    ".venv\Scripts\python.exe" -m pip install --quiet -e ".[all]"
)
".venv\Scripts\python.exe" -m memebot restart --reason "updated with update-memebot.bat"
if errorlevel 1 (
    echo.
    echo The bot is not running under the supervisor. Start it with start-memebot.bat.
)
echo.
pause
