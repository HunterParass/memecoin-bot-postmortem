@echo off
REM Download the newest version of memebot and restart it on the new code.
REM Double-click it (for example over remote desktop). Open positions are kept.
REM Only moves forward to the online version: files you edited here are never overwritten.
title memebot update
cd /d "%~dp0..\.."
git pull --ff-only
if errorlevel 1 (
    echo.
    echo git pull failed ^(no internet, or files of the bot were edited on this PC^). Nothing changed.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m pip install --quiet -e .
".venv\Scripts\python.exe" -m memebot restart --reason "updated with update-memebot.bat"
if errorlevel 1 (
    echo.
    echo The bot is not running under the supervisor. Start it with start-memebot.bat.
)
echo.
pause
